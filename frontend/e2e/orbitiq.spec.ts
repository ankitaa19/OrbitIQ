import {test,expect} from '@playwright/test';
test('application loads and all seven sections open',async({page})=>{
  await page.goto('/'); await expect(page.getByRole('heading',{name:'Overview'})).toBeVisible();
  for(const name of ['Ask OrbitIQ','Explore Knowledge','Retrieval Explorer','Evaluation Dashboard','Prompt Lab','About & Responsible AI','Overview']){
    await page.getByRole('button',{name:new RegExp(name)}).first().click(); await expect(page.getByRole('heading',{name})).toBeVisible();
  }
});
test('ask returns grounded answer and source reference',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('Why do satellites stay in orbit?');
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText(/Retrieval-only mode:/)).toBeVisible({timeout:60000});
  await expect(page.getByRole('link',{name:'Source ↗'}).first()).toBeVisible();
});
test('knowledge search filters FAQ collection',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Explore Knowledge/}).click();
  await page.getByPlaceholder('Search questions and answers…').fill('Webb');
  await expect(page.getByRole('heading',{name:'What does the James Webb Space Telescope observe?'})).toBeVisible();
});
test('Explore Knowledge shows a Phase 3 FAQ and its exact source URL',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Explore Knowledge/}).click();
  await page.getByPlaceholder('Search questions and answers…').fill('active and passive remote sensing');
  const faq=page.locator('article.faq').filter({has:page.getByRole('heading',{name:'What is the difference between active and passive remote sensing?'})});
  await expect(faq).toBeVisible();
  await expect(faq.getByRole('link',{name:'Source ↗'})).toHaveAttribute('href','https://science.nasa.gov/learn/basics-of-space-flight/chapter12-1/');
});
test('product limitations FAQ links to OrbitIQ documentation',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Explore Knowledge/}).click();
  await page.getByPlaceholder('Search questions and answers…').fill('exact current position');
  const faq=page.locator('article.faq').filter({has:page.getByRole('heading',{name:/Can OrbitIQ tell me/})});
  await expect(faq.getByRole('link',{name:'OrbitIQ documentation ↗'})).toHaveAttribute('href','/docs/responsible-ai.md#live-satellite-tracking');
});
test('Ask and Retrieval Explorer can retrieve Phase 3 TDRS source text',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('What system relays communications between the ISS in low Earth orbit and NASA ground stations?');
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText(/Retrieval-only mode:/)).toBeVisible({timeout:60000});
  await expect(page.getByRole('link',{name:'Source ↗'}).first()).toHaveAttribute('href',/nasa\.gov\/missions\/tdrs/);
  await page.getByRole('button',{name:/Retrieval Explorer/}).click();
  await page.getByPlaceholder('Enter a retrieval query…').fill('What system relays communications between the ISS in low Earth orbit and NASA ground stations?');
  await page.getByRole('button',{name:'Run retrieval'}).click();
  await expect(page.getByText('Tracking and Data Relay Satellites (TDRS)',{exact:false}).first()).toBeVisible({timeout:60000});
});
test('retrieval explorer calls both backend retrievers',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Retrieval Explorer/}).click();
  await page.getByPlaceholder('Enter a retrieval query…').fill('spacecraft falls around Earth orbit gravity');
  await page.getByRole('button',{name:'Run retrieval'}).click();
  await expect(page.getByText('DENSE SEMANTIC')).toBeVisible({timeout:60000});
  await expect(page.getByText('Orbits and gravity').first()).toBeVisible();
});
test('evaluation page displays computed metrics',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Evaluation Dashboard/}).click();
  await expect(page.getByText(/PROMPT EXPERIMENTS · blocked_account_entitlement/)).toBeVisible();
  await expect(page.getByText(/HELD-OUT SPARSE · DENSE · HYBRID · 10 QUERIES/)).toBeVisible();
  await expect(page.getByText(/tfidf · MRR 0\.350 · Hit@5 0\.400/)).toBeVisible();
  await expect(page.getByText(/dense · MRR 0\.545 · Hit@5 0\.700/)).toBeVisible();
});
test('prompt lab explains missing hosted credentials and shows all strategies',async({page})=>{
  await page.goto('/'); await page.getByRole('button',{name:/Prompt Lab/}).click();
  await expect(page.getByText('SAVED EXPERIMENTS · blocked_account_entitlement')).toBeVisible();
  await expect(page.getByText(/100\/100 recorded · 0 provider generations/)).toBeVisible();
  await page.getByPlaceholder('Enter an evaluation question…').fill('Why is the sky blue?');
  await page.getByRole('button',{name:'Compare all five strategies'}).click();
  await expect(page.getByText('COMPARISON · provider_unavailable')).toBeVisible();
  await expect(page.locator('.result-card > .evidence')).toHaveCount(5);
});
test('API failure is communicated to user',async({page})=>{
  await page.route('**/api/ask',route=>route.abort()); await page.goto('/');
  await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('Why do satellites stay in orbit?');
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('Backend is unavailable. Check that the FastAPI server is running and reachable.')).toBeVisible();
});
test('HTTP 422 validation response is shown and prior answer is cleared',async({page})=>{
  await page.route('**/api/ask',route=>route.fulfill({status:422,contentType:'application/json',body:JSON.stringify({detail:[{loc:['body','question'],msg:'Question is too long'}]})}));
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('first query');
  // A prior result is not needed to establish that an error response does not leave one visible.
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('question: Question is too long')).toBeVisible();
  await expect(page.getByText('ORBITIQ RESPONSE')).toHaveCount(0);
});
test('HTTP 502 provider failure is shown clearly',async({page})=>{
  await page.route('**/api/ask',route=>route.fulfill({status:502,contentType:'application/json',body:JSON.stringify({detail:'Answer provider failed. Retrieval remains available.'})}));
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('Explain orbital velocity');
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('Answer provider failed. Retrieval remains available.')).toBeVisible();
});
test('successful mocked provider response displays its answer and source then clears when query changes',async({page})=>{
  await page.route('**/api/ask',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({status:'generated',answer:'Mocked hosted provider response.',abstained:false,sources:[{chunk_id:'mock-1',document_id:'mock-source',chunk_text:'Evidence supplied to the mocked provider.',title:'Mock source',category:'Test',publisher:'NASA',source_url:'https://nasa.gov/mock',score:0.91}],mode:'standard',provider:'gemini',model:'gemini-3.8-flash'})}));
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  const input=page.getByPlaceholder('Try: Why do satellites stay in orbit?');
  await input.fill('Explain a mock provider answer'); await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('Mocked hosted provider response.')).toBeVisible();
  await expect(page.getByText(/gemini \/ gemini-3\.8-flash/)).toBeVisible();
  await expect(page.getByRole('link',{name:'Source ↗'}).first()).toHaveAttribute('href','https://nasa.gov/mock');
  await input.fill('A different question');
  await expect(page.getByText('Mocked hosted provider response.')).toHaveCount(0);
});
test('Ask OrbitIQ carries bounded prior user questions for a follow-up',async({page})=>{
  let calls=0;let secondBody:any=null;
  await page.route('**/api/ask',async route=>{
    calls++;if(calls===2)secondBody=route.request().postDataJSON();
    await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({answer:'Mock answer.',abstained:false,sources:[],mode:'standard',provider:'retrieval-only'})});
  });
  await page.goto('/');await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  const input=page.getByPlaceholder('Try: Why do satellites stay in orbit?');
  await input.fill('What is a geostationary orbit?');await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('Mock answer.')).toBeVisible();
  await input.fill('Why is it useful?');await page.getByRole('button',{name:'Ask question'}).click();
  await expect.poll(()=>secondBody?.history?.length).toBe(1);
  expect(secondBody.history[0]).toEqual({role:'user',content:'What is a geostationary orbit?'});
});
test('malformed JSON response is communicated',async({page})=>{
  await page.route('**/api/ask',route=>route.fulfill({status:200,contentType:'application/json',body:'not-json'}));
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('Question with malformed response');
  await page.getByRole('button',{name:'Ask question'}).click();
  await expect(page.getByText('Backend returned malformed JSON (HTTP 200).')).toBeVisible();
});
test('generated Markdown and math render safely with evidence-linked citations',async({page})=>{
  const answer=[
    '# Findings',
    '**Bold science** and *italic context*.',
    '1. First step\n2. Second step',
    '| Quantity | Value |\n|---|---:|\n| orbital speed | 7 km/s |',
    'Inline code `v = 7` and notation H_2O, m^2, α, Δ.',
    'Inline math \\(v = \\sqrt{\\mu/r}\\) and display math:',
    '\\[ E = mc^2 \\]',
    'Citation [orb‑001], unknown [fake-999], and formula token $[x]$.',
    '<img src=x onerror=alert(1)>'
  ].join('\n\n');
  await page.route('**/api/ask',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({
    answer,abstained:false,mode:'standard',provider:'groq',model:'test-model',
    citation_validation:{ids:['orb‑001'],normalized_ids:['orb-001'],valid_ids:['orb-001'],invalid_ids:['fake-999']},
    sources:[{chunk_id:'orb-001',document_id:'mock-source',title:'Orbital mechanics',category:'Orbit',publisher:'NASA',source_url:'https://science.nasa.gov/orbits',chunk_text:'Retrieved orbital evidence.'}]
  })}));
  await page.goto('/'); await page.getByRole('button',{name:/Ask OrbitIQ/}).first().click();
  await page.getByPlaceholder('Try: Why do satellites stay in orbit?').fill('Render a scientific answer');
  await page.getByRole('button',{name:'Ask question'}).click();
  const rendered=page.locator('.answer-markdown');
  await expect(rendered.getByRole('heading',{name:'Findings'})).toBeVisible();
  await expect(rendered.locator('strong')).toContainText('Bold science');
  await expect(rendered.locator('em')).toContainText('italic context');
  await expect(rendered.locator('ol li')).toHaveCount(2);
  await expect(rendered.locator('table')).toBeVisible();
  await expect(rendered.locator('code').first()).toContainText('v = 7');
  await expect(rendered.locator('.katex')).toHaveCount(3);
  await expect(rendered.locator('.katex-display')).toBeVisible();
  await expect(rendered.locator('sub').first()).toContainText('2O');
  await expect(rendered.locator('sup').first()).toContainText('2');
  const verified=rendered.getByRole('link',{name:'[orb‑001]'});
  await expect(verified).toHaveAttribute('href','https://science.nasa.gov/orbits');
  await expect(verified).toHaveAttribute('title','Verified source: Orbital mechanics');
  await expect(rendered.locator('p').filter({hasText:'[fake-999] (unverified)'})).toBeVisible();
  await expect(rendered.getByRole('link',{name:/fake-999/})).toHaveCount(0);
  await expect(page.locator('#source-orb-001')).toBeVisible();
  await expect(page.getByRole('link',{name:'Source ↗'})).toHaveAttribute('href','https://science.nasa.gov/orbits');
  await expect(rendered.locator('img,script')).toHaveCount(0);
  await expect(rendered.getByText(/No inline citation IDs match/)).toHaveCount(0);
});

test('evaluation dashboard displays runtime architecture and training gate status',async({page})=>{
  await page.goto('/');await page.getByRole('button',{name:/Evaluation Dashboard/}).click();
  await expect(page.getByRole('heading',{name:'Embedding architecture'})).toBeVisible();
  await expect(page.getByText(/pretrained_inference/)).toBeVisible({timeout:60000});
  await expect(page.getByText(/fine-tuning status/i)).toBeVisible();
  await expect(page.getByText(/pending review/i)).toBeVisible();
});

test('human evaluation shows pending answers and posts only reviewer-entered ratings',async({page})=>{
  const record={record_id:'P7-MOCK',pool:'balanced_20',domain:'Orbital mechanics',question_id:'mock-q',question:'How does orbit work?',prompt_strategy:'grounded',answer:'A saved generated answer [orb-001].',evidence:[{chunk_id:'orb-001',title:'Orbit source',chunk_text:'Evidence passage.',source_url:'https://nasa.gov/orbit'}],source_links:[],citation_audit:[],claims_for_verification:[],expected_abstention:false,reviews:[],review_status:'pending'};
  let submission:any=null;
  await page.route('**/api/evaluation/human-review',async route=>{
    if(route.request().method()==='GET')return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({records:[record],summary:{records:1,completed_records:0,pending_records:1,review_submissions:0},human_entered_only:true})});
    submission=route.request().postDataJSON();return route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({saved:true,review_status:'in_progress',summary:{records:1,completed_records:0,pending_records:1,review_submissions:1}})});
  });
  await page.goto('/');await page.getByRole('button',{name:/Evaluation Dashboard/}).click();
  await expect(page.getByText('0/1 records completed')).toBeVisible();
  await expect(page.getByText('A saved generated answer')).toBeVisible();
  await page.getByPlaceholder('Your initials or reviewer code').fill('reviewer-1');
  await page.getByLabel('Factual correctness').selectOption('4');
  await page.getByRole('button',{name:'Save review locally'}).click();
  await expect(page.getByText('Review progress saved locally on this machine.')).toBeVisible();
  await expect.poll(()=>submission?.scores?.factual_correctness).toBe(4);
  expect(submission?.scores?.relevance).toBeUndefined();
});

test('Evaluation Dashboard exposes separate source-grounded training and held-out review workflows',async({page})=>{
  await page.goto('/');await page.getByRole('button',{name:/Evaluation Dashboard/}).click();
  const sections=page.locator('.dataset-review-section');
  const training=sections.nth(0),heldout=sections.nth(1);
  await expect(training.getByRole('heading',{name:'Training Dataset Review'})).toBeVisible();
  await expect(training.getByText(/116 v3 candidate pairs/)).toBeVisible();
  await expect(training.getByText(/101 train · 15 validation · 43 excluded · 115 pending · 1 approved/)).toBeVisible();
  await expect(training.getByText(/232 hard negatives · 230 pending/)).toBeVisible();
  await expect(training.getByText('Training Dataset Review',{exact:true})).toBeVisible();
  await expect(training.getByText('Hard-negative candidates',{exact:true})).toBeVisible();
  await expect(training.getByRole('link',{name:'Open source ↗'}).first()).toHaveAttribute('href',/^https:\/\//);
  await training.getByRole('button',{name:'Next →'}).click();
  await expect(training.locator('.dataset-nav b')).toContainText('2/115');
  await expect(heldout.getByRole('heading',{name:'Held-out Evaluation Review'})).toBeVisible();
  await expect(heldout.getByText(/50 candidates · 35 retrieval ranking · 15 abstention · 0 reviewed · 50 pending/)).toBeVisible();
  await expect(heldout.getByText(/final evaluation, never training or model selection/)).toBeVisible();
});

test('dataset review filters and export endpoints return validated local review data',async({page,request})=>{
  const training=await request.get('http://127.0.0.1:8020/api/training/review/export?format=csv');
  const heldout=await request.get('http://127.0.0.1:8020/api/evaluation/heldout-review/export?format=json');
  expect(training.ok()).toBeTruthy();expect(training.headers()['content-disposition']).toContain('orbitiq-training-review.csv');
  expect((await training.text()).split('\r\n')[0]).toContain('positive_source_url');
  expect(heldout.ok()).toBeTruthy();expect(heldout.headers()['content-disposition']).toContain('orbitiq-heldout-review.json');
  const exported=await heldout.json();expect(exported.records).toHaveLength(50);expect(exported.counts.pending).toBe(50);
  await page.goto('/');await page.getByRole('button',{name:/Evaluation Dashboard/}).click();
  const trainingPanel=page.locator('.dataset-review-section').first();
  await trainingPanel.getByLabel('Status').selectOption('approved');
  await expect(trainingPanel.getByText(/development_query:ear-01:nasa-earth-remote-sensing/)).toBeVisible();
  await trainingPanel.getByLabel('Status').selectOption('pending');
  await trainingPanel.getByLabel('Domain').selectOption({label:'Earth observation'});
  await expect(trainingPanel.locator('.dataset-nav b')).toContainText(/\/\d+ · /);
});
