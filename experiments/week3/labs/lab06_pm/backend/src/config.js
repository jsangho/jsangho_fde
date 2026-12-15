// 환경 변수 · .env.example 참고
import path from 'node:path'

const env = process.env
const DEV_SECRET = 'dev-only-change-me'

export const config = {
  port: Number(env.PORT || 4000),
  dbPath: path.resolve(env.DB_PATH || './data/pm.db'),
  jwtSecret: env.JWT_SECRET || DEV_SECRET,
  jwtExpiresIn: env.JWT_EXPIRES_IN || '12h',
  appSecret: env.APP_SECRET || DEV_SECRET,          // API Key 암호화 키 재료
  corsOrigin: (env.CORS_ORIGIN || 'http://localhost:5173').split(',').map((s) => s.trim()),
  mcpUrl: env.MCP_URL || 'http://localhost:8000/mcp',               // backend 가 상태 확인용으로 접속하는 주소
  mcpPublicUrl: env.MCP_PUBLIC_URL || env.MCP_URL || 'http://localhost:8000/mcp',   // 화면에 보여 줄 주소 (PC Agent 연결용)
  mcpToken: env.MCP_TOKEN || '',                    // MCP 서버가 쓰는 서비스 토큰 (비우면 사용 안 함)
}

if (config.jwtSecret === DEV_SECRET || config.appSecret === DEV_SECRET) {
  console.warn('[경고] JWT_SECRET / APP_SECRET 기본값 사용 중 · 실제 배포 전에 .env 에서 바꾸세요')
}
