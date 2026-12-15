#!/usr/bin/env bash
# "저녁 피크" 장애 시나리오 (약 20분). 실제 장애처럼 겹치고, 길이가 제각각이고, 일부만 피해를 본다.
#   0:00  배차 지연 9분 (주문의 75%, 비 오는 저녁 배달 구역 몇 곳)
#   3:00  결제 오류 3분 20초 (결제의 80%, 카드사 한 곳) ← 배차 지연과 겹침
#  13:00  가게 접수 오류 4분 (5곳 중 4곳, 같은 주문 단말 회사를 쓰는 가게)
# 실행: setsid nohup ~/hw_zabbix/server/run_peak.sh > ~/hw_zabbix/run_peak.log 2>&1 &
F="docker exec hwzbx-order-api python fault.py"
ts() { TZ=Asia/Seoul date +%H:%M:%S; }
say() { echo "$(ts) $*"; }
$F none >/dev/null
say "배차 지연 시작 (주문 75%)";        $F add dispatch 0.75 | tail -1; sleep 180
say "결제 오류 시작 (결제 80%)";        $F add error 0.8 | tail -1;     sleep 200
say "결제 오류 끝";                     $F off error | tail -1;          sleep 160
say "배차 지연 끝";                     $F off dispatch | tail -1;       sleep 240
say "가게 접수 오류 시작 (S-01~S-04)";  $F add store S-01,S-02,S-03,S-04 | tail -1; sleep 240
say "가게 접수 오류 끝";                $F none | tail -1;               sleep 180
say "시나리오 끝"
