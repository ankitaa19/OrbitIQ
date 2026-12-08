import {defineConfig,devices} from '@playwright/test';

const frontendURL='http://localhost:3000';
const backendURL='http://localhost:8000';

export default defineConfig({
  testDir:'./e2e',
  fullyParallel:false,
  timeout:60000,
  reporter:'list',
  use:{baseURL:frontendURL,trace:'retain-on-failure'},
  projects:[{name:'chromium',use:{...devices['Desktop Chrome']}}],
  webServer:[
    {
      command:'../backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000',
      env:{ORBITIQ_CORS_ORIGINS:'http://localhost:3000,http://127.0.0.1:3000',ORBITIQ_LLM_PROVIDER:'none',GEMINI_API_KEY:'',OPENAI_API_KEY:'',GROQ_API_KEY:''},
      cwd:'../backend',url:`${backendURL}/api/health`,reuseExistingServer:false,timeout:180000
    },
    {
      command:'npm run dev -- --hostname 127.0.0.1 --port 3000',
      env:{NEXT_PUBLIC_API_URL:`${backendURL}/api`},
      url:frontendURL,reuseExistingServer:false,timeout:120000
    }
  ]
});
