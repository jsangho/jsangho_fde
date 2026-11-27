/** @type {import('next').NextConfig} */
const nextConfig = {
  // 정적 내보내기: 빌드 결과(out/)를 FastAPI가 그대로 제공한다.
  output: "export",
  trailingSlash: true,
  reactStrictMode: true,
};
export default nextConfig;
