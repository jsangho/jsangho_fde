#!/usr/bin/env bash
# 배포 서버 설정 바꾸기. 내 PC(WSL)에서 실행한다. ssh(별칭 hermes)와 gh 로그인이 필요하다.
#
#   deploy/ops.sh status               지금 설정 보기
#   deploy/ops.sh domain <도메인>      도메인으로 HTTPS 접속 (Caddy가 인증서를 자동 발급)
#   deploy/ops.sh domain ip            도메인 없이 http://<서버 IP> 로 되돌리기
#   deploy/ops.sh folder <서버 경로>   서버 배포 폴더 옮기기 (다시 배포하고 옛 폴더 삭제)
#   deploy/ops.sh host <새 IP>         서버 IP가 바뀌었을 때 Secret과 ssh 설정 고치기
#
# 환경변수: SSH_ALIAS(기본 hermes), REPO(기본 jsangho/jsangho_fde)
set -euo pipefail

SSH_ALIAS="${SSH_ALIAS:-hermes}"
REPO="${REPO:-jsangho/jsangho_fde}"
APP_PORT=8080
CADDYFILE=/etc/caddy/Caddyfile

die() { echo "오류: $*" >&2; exit 1; }
say() { echo "== $*"; }

server_ip() { ssh -G "$SSH_ALIAS" 2>/dev/null | awk '$1=="hostname"{print $2}'; }

# 워크플로를 실행하고 끝날 때까지 기다린다. 실패하면 멈춘다.
run_deploy() {
  say "배포 워크플로 실행"
  local before
  before="$(gh run list -R "$REPO" --workflow Deploy -L 1 --json databaseId -q '.[0].databaseId' 2>/dev/null || true)"
  gh workflow run Deploy -R "$REPO" --ref master
  local id=""
  for _ in $(seq 1 30); do
    sleep 2
    id="$(gh run list -R "$REPO" --workflow Deploy -L 1 --json databaseId -q '.[0].databaseId')"
    [ -n "$id" ] && [ "$id" != "$before" ] && break
  done
  [ -n "$id" ] && [ "$id" != "$before" ] || die "새 배포 실행을 찾지 못했습니다. Actions 탭을 확인하세요."
  gh run watch "$id" -R "$REPO" --exit-status >/dev/null || die "배포 실패: gh run view $id -R $REPO --log-failed"
  say "배포 성공 (실행 $id)"
}

cmd_status() {
  say "서버: $SSH_ALIAS ($(server_ip))"
  say "저장소 변수 DEPLOY_DIR: $(gh variable list -R "$REPO" --json name,value -q '.[]|select(.name=="DEPLOY_DIR").value' 2>/dev/null | grep . || echo '(없음, 기본 ~/jsangho_fde)')"
  ssh "$SSH_ALIAS" "echo '== 마지막 배포 폴더:' \$(cat ~/.fde_deploy_dir 2>/dev/null || echo '(기록 없음)');
    echo '== 컨테이너:'; docker ps --filter name=fde-web --format '{{.Names}} {{.Status}}';
    echo '== Caddyfile:'; cat $CADDYFILE"
}

write_caddy() {  # $1 = Caddyfile 내용
  local content="$1" stamp
  stamp="$(date +%Y%m%d-%H%M%S)"
  printf '%s\n' "$content" | ssh "$SSH_ALIAS" "set -e
    sudo cp $CADDYFILE $CADDYFILE.bak-$stamp
    cat > /tmp/Caddyfile.new
    if sudo caddy validate --config /tmp/Caddyfile.new --adapter caddyfile >/dev/null 2>&1; then
      sudo mv /tmp/Caddyfile.new $CADDYFILE
      sudo systemctl reload caddy
    else
      sudo caddy validate --config /tmp/Caddyfile.new --adapter caddyfile; rm -f /tmp/Caddyfile.new; exit 1
    fi"
  say "Caddy 설정 적용 (백업: $CADDYFILE.bak-$stamp)"
}

cmd_domain() {
  local domain="${1:-}"
  [ -n "$domain" ] || die "사용법: $0 domain <도메인> | ip"
  local ip; ip="$(server_ip)"

  if [ "$domain" = "ip" ]; then
    write_caddy ":80 {
	reverse_proxy 127.0.0.1:$APP_PORT
}"
    curl -fsS -o /dev/null --max-time 10 "http://$ip/health" && say "확인: http://$ip"
    return
  fi

  [[ "$domain" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || die "도메인 형식이 아닙니다: $domain"
  local resolved; resolved="$( (getent ahostsv4 "$domain" || true) | awk '{print $1}' | sort -u | tr '\n' ' ')"
  [ -n "$resolved" ] || die "$domain 이 아직 어떤 IP로도 연결되지 않습니다. DNS에 A 레코드($ip)를 먼저 만드세요."
  if [[ " $resolved" != *" $ip "* ]]; then
    echo "주의: $domain → $resolved (서버 $ip 아님). Cloudflare 프록시(주황 구름)면 정상이고, SSL 모드를 Full(strict)로 두세요."
  fi

  write_caddy "$domain {
	reverse_proxy 127.0.0.1:$APP_PORT
}"
  say "인증서 발급을 기다리는 중 (최대 60초)"
  for _ in $(seq 1 12); do
    if curl -fsS -o /dev/null --max-time 5 "https://$domain/health"; then say "확인: https://$domain"; return; fi
    sleep 5
  done
  die "https://$domain 응답이 없습니다. 서버 로그: ssh $SSH_ALIAS 'sudo journalctl -u caddy -n 50'"
}

cmd_folder() {
  local new="${1:-}"
  [ -n "$new" ] || die "사용법: $0 folder <서버 경로, 예: ~/apps/fde>"
  [[ "$new" =~ ^(~|/home/|\$HOME) ]] || die "홈 폴더 아래 경로만 씁니다: $new"
  [[ "$new" != *" "* ]] || die "경로에 공백은 쓰지 않습니다."

  local old; old="$(ssh "$SSH_ALIAS" 'cat ~/.fde_deploy_dir 2>/dev/null || echo "$HOME/jsangho_fde"')"
  # ~ 와 $HOME 을 서버의 실제 홈 경로로 바꾼다.
  local new_abs; new_abs="$(ssh "$SSH_ALIAS" bash -s -- "$new" <<'EOF'
d="$1"; d="${d/#\~/$HOME}"; d="${d/#\$HOME/$HOME}"
mkdir -p "$(dirname "$d")"; echo "$d"
EOF
)"
  [ "$old" != "$new_abs" ] || { say "이미 $new_abs 입니다."; return; }

  say "배포 폴더 변경: $old → $new_abs"
  gh variable set DEPLOY_DIR -R "$REPO" --body "$new_abs"
  run_deploy

  # 새 폴더로 배포가 끝났으면 옛 폴더를 지운다(홈 아래의 git 저장소일 때만).
  ssh "$SSH_ALIAS" bash -s -- "$old" "$new_abs" <<'EOF'
old="$1"; new="$2"
[ "$(cat ~/.fde_deploy_dir 2>/dev/null)" = "$new" ] || { echo "새 폴더 배포 기록이 없어 옛 폴더를 남겨 둡니다."; exit 0; }
case "$old" in "$HOME"/?*) ;; *) echo "옛 폴더가 홈 아래가 아니라 남겨 둡니다: $old"; exit 0;; esac
case "$new/" in "$old"/*) echo "새 폴더가 옛 폴더 안에 있어 남겨 둡니다: $old"; exit 0;; esac
if [ -d "$old/.git" ]; then rm -rf "$old" && echo "== 옛 폴더 삭제: $old"; fi
EOF
  curl -fsS -o /dev/null --max-time 10 "http://$(server_ip)/health" 2>/dev/null && say "서비스 정상" || true
}

cmd_host() {
  local ip="${1:-}"
  [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || die "사용법: $0 host <새 IP>"
  local cfg="$HOME/.ssh/config"
  grep -q "^Host $SSH_ALIAS\$" "$cfg" || die "$cfg 에 Host $SSH_ALIAS 항목이 없습니다."
  cp "$cfg" "$cfg.bak-$(date +%Y%m%d-%H%M%S)"
  # Host 블록 안의 HostName 한 줄만 바꾼다.
  awk -v h="$SSH_ALIAS" -v ip="$ip" '
    /^Host / { inblk = ($2 == h) }
    inblk && $1 == "HostName" { sub(/HostName .*/, "HostName " ip) }
    { print }' "$cfg" > "$cfg.tmp" && mv "$cfg.tmp" "$cfg" && chmod 600 "$cfg"
  say "~/.ssh/config 의 $SSH_ALIAS → $ip"
  gh secret set SSH_HOST -R "$REPO" --body "$ip"
  say "GitHub Secret SSH_HOST → $ip"
  ssh -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10 "$SSH_ALIAS" true && say "새 서버 접속 확인"
  echo "도메인을 쓰고 있으면 DNS A 레코드도 $ip 로 바꾸세요."
}

case "${1:-}" in
  status) cmd_status ;;
  domain) cmd_domain "${2:-}" ;;
  folder) cmd_folder "${2:-}" ;;
  host)   cmd_host "${2:-}" ;;
  *) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
