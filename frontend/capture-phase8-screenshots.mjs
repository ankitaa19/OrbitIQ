import { chromium } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const projectRoot=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const names=['Overview','Ask OrbitIQ','Explore Knowledge','Retrieval Explorer','Evaluation Dashboard','Prompt Lab','About & Responsible AI'];
const out=path.join(projectRoot,'docs/screenshots/phase8');await mkdir(out,{recursive:true});
const browser=await chromium.launch({headless:true});const page=await browser.newPage({viewport:{width:1440,height:1000},deviceScaleFactor:1});
const consoleErrors=[],pageErrors=[],failed=[];
page.on('console',msg=>{if(msg.type()==='error')consoleErrors.push(msg.text())});
page.on('pageerror',error=>pageErrors.push(error.message));
page.on('requestfailed',request=>failed.push({url:request.url(),error:request.failure()?.errorText}));
await page.goto('http://localhost:3020',{waitUntil:'networkidle'});
await page.getByRole('heading',{name:'Overview',exact:true}).waitFor({state:'visible'});
const sectionNav=page.locator('aside nav button');
for(const name of names){
 await sectionNav.filter({hasText:name}).first().click();
 await page.getByRole('heading',{name,exact:true}).waitFor({state:'visible'});
 if(name==='Ask OrbitIQ'){
  // Keep screenshot capture quota-free; saved actual provider answers are shown in Prompt Lab below.
 }else if(name==='Explore Knowledge'){
  await page.locator('article.faq').first().waitFor({state:'visible',timeout:20000});
 }else if(name==='Evaluation Dashboard'){
  await page.locator('.result-card').filter({hasText:'HELD-OUT SPARSE'}).waitFor({state:'visible',timeout:20000});
  await page.locator('.result-card').filter({hasText:'RETRIEVAL ABLATIONS'}).waitFor({state:'visible',timeout:20000});
  await page.locator('.architecture-card .architecture-flow').waitFor({state:'visible',timeout:20000});
  await page.getByText(/actual training performed: yes/).waitFor({state:'visible',timeout:20000});
 }else if(name==='Prompt Lab'){
  await page.locator('.result-card').filter({hasText:'SAVED EXPERIMENTS'}).waitFor({state:'visible',timeout:20000});
 }
 const filename=name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
 await page.screenshot({path:path.join(out,`${filename}.png`),fullPage:true});
}
const desktopAudit=await page.evaluate(()=>({lang:document.documentElement.lang,hasMain:!!document.querySelector('main'),hasNav:!!document.querySelector('nav'),h1Count:document.querySelectorAll('h1').length,unnamedButtons:[...document.querySelectorAll('button')].filter(b=>!(b.getAttribute('aria-label')||b.innerText||b.title).trim()).length,imagesMissingAlt:[...document.images].filter(i=>!i.hasAttribute('alt')).length}));
await page.setViewportSize({width:390,height:844});const mobile=[];
for(const name of names){await sectionNav.filter({hasText:name}).first().click();await page.getByRole('heading',{name,exact:true}).waitFor({state:'visible'});if(name==='Evaluation Dashboard')await page.locator('.result-card').filter({hasText:'HELD-OUT SPARSE'}).waitFor({state:'visible',timeout:20000});if(name==='Prompt Lab')await page.locator('.result-card').filter({hasText:'SAVED EXPERIMENTS'}).waitFor({state:'visible',timeout:20000});mobile.push(await page.evaluate(()=>({section:document.querySelector('h1')?.innerText,viewport:innerWidth,documentWidth:document.documentElement.scrollWidth,bodyWidth:document.body.scrollWidth,hasHorizontalOverflow:document.documentElement.scrollWidth>innerWidth})));}
await browser.close();
console.log(JSON.stringify({screenshots:out,sections:names.length,desktopAudit,mobile,consoleErrors,pageErrors,failedRequests:failed.filter(x=>x.url.includes('/api/'))},null,2));
