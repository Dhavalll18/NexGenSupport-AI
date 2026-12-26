const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
 testDir: './tests', timeout: 45000,
 use: { baseURL: 'http://127.0.0.1:3000', browserName: 'chromium' },
 webServer: [
  { command: 'cd ../backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000', url:'http://127.0.0.1:8000/health', timeout:60000, reuseExistingServer:false, env:{ADMIN_PASSWORD:'ci-only-demo-password',JWT_SECRET:'ci-only-not-production-key-32-characters',SQLITE_PATH:'/tmp/nexgensupport-ci-browser.db',DATABASE_URL:'',GEMINI_API_KEY:'',GOOGLE_API_KEY:''} },
  { command: 'npm run start -- -p 3000', url:'http://127.0.0.1:3000', timeout:60000, reuseExistingServer:false }
 ]
});
