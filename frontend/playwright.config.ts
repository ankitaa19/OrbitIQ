import {defineConfig,devices} from '@playwright/test';

const frontendURL='http://localhost:3020';
const backendURL='http://localhost:8020';

export default defineConfig({
  testDir:'./e2e',
  fullyParallel:false,
  timeout:60000,
  reporter:'list',
  use:{baseURL:frontendURL,trace:'retain-on-failure'},
  projects:[{name:'chromium',use:{...devices['Desktop Chrome']}}],
  webServer:[
    {
      command:'../backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8020',
      env:{ORBITIQ_CORS_ORIGINS:'http://localhost:3020,http://127.0.0.1:3020',ORBITIQ_LLM_PROVIDER:'none',GEMINI_API_KEY:'',OPENAI_API_KEY:'',GROQ_API_KEY:'',HF_HUB_OFFLINE:'1',TRANSFORMERS_OFFLINE:'1'},
      cwd:'../backend',url:`${backendURL}/api/health`,reuseExistingServer:true,timeout:180000
    },
    {
      command:'npm run dev -- --hostname 127.0.0.1 --port 3020',
      env:{NEXT_PUBLIC_API_URL:`${backendURL}/api`},
      url:frontendURL,reuseExistingServer:true,timeout:120000
    }
  ]
});
