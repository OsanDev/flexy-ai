import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync, unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

// Android WebView implements the page-level CDP domains but not the desktop
// Browser.setDownloadBehavior command used by Playwright connectOverCDP.
const email = `android-ci-${Date.now()}@example.test`;
const source = join(tmpdir(), `jodivk-${Date.now()}.webm`);
const output = join(tmpdir(), `jodivk-${Date.now()}.mp4`);
execFileSync("ffmpeg", ["-hide_banner","-loglevel","error","-y","-f","lavfi","-i","testsrc2=size=640x360:rate=24:duration=2","-c:v","libvpx","-deadline","realtime","-cpu-used","8",source], {stdio:"pipe"});

let socket;
let seq = 0;
const pending = new Map();
try {
  const targets = await (await fetch("http://127.0.0.1:9222/json/list")).json();
  const target = targets.find(x => x.type === "page" && x.url.startsWith("https://localhost"));
  if (!target?.webSocketDebuggerUrl) throw new Error("Android WebView DevTools page target not found");
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve,reject) => {
    socket.addEventListener("open",resolve,{once:true});
    socket.addEventListener("error",reject,{once:true});
  });
  socket.addEventListener("message", event => {
    const msg = JSON.parse(event.data);
    if (!msg.id || !pending.has(msg.id)) return;
    const p = pending.get(msg.id); pending.delete(msg.id);
    msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result);
  });
  const send = (method,params={}) => new Promise((resolve,reject) => {
    const id = ++seq; pending.set(id,{resolve,reject});
    socket.send(JSON.stringify({id,method,params}));
    const timer = setTimeout(() => { if(pending.has(id)){pending.delete(id);reject(new Error("CDP timeout: "+method));}},30000);
    pending.get(id).timer = timer;
  });
  const evaluate = async expression => {
    const r = await send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});
    if(r.exceptionDetails) throw new Error("WebView JavaScript evaluation failed: "+JSON.stringify({text:r.exceptionDetails.text,line:r.exceptionDetails.lineNumber,column:r.exceptionDetails.columnNumber,exception:r.exceptionDetails.exception?.description,details:r.exceptionDetails.exception?.value}));
    return r.result?.value;
  };
  const waitFor = async (expression,label,timeout=30000) => {
    const end=Date.now()+timeout;
    let lastEvaluationError=null;
    while(Date.now()<end){
      // WebView may briefly have no document.body while React or an auth
      // redirect is navigating. Treat that as a transient state, not a test
      // failure; the next poll checks the same acceptance condition.
      try { if(await evaluate(expression))return; lastEvaluationError=null; }
      catch(error) { lastEvaluationError=String(error); }
      await new Promise(r=>setTimeout(r,300));
    }
    const diagnostic=await evaluate("({readyState:document.readyState,url:location.href,body:document.body?document.body.innerText.slice(-5000):null,network:window.__jodivk&&window.__jodivk.network||[],fetchErrors:window.__jodivk&&window.__jodivk.fetchErrors||[]})").catch(e=>({evaluationError:String(e)}));
    throw new Error("Timed out waiting for "+label+"; lastEvaluationError="+JSON.stringify(lastEvaluationError)+"; diagnostics="+JSON.stringify(diagnostic));
  };
  const setControl = async (label,value) => {
    const ok=await evaluate(`(() => {const wanted=${JSON.stringify(label.toLowerCase())};const l=[...document.querySelectorAll('label')].find(x=>x.innerText.trim().toLowerCase()===wanted);const e=(l&&(l.control||l.querySelector('input,textarea,select')))||[...document.querySelectorAll('input,textarea,select')].find(x=>(x.getAttribute('aria-label')||'').trim().toLowerCase()===wanted||(x.getAttribute('placeholder')||'').trim().toLowerCase()===wanted);if(!e)return false;const d=(function(){var d=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value');return d&&d.set})();d?d.call(e,${JSON.stringify(value)}):e.value=${JSON.stringify(value)};e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return true})()`);
    if(!ok){const controls=await evaluate("({labels:[...document.querySelectorAll('label')].map(x=>x.innerText.trim()),fields:[...document.querySelectorAll('input,textarea,select')].map(x=>({tag:x.tagName,type:x.type||null,placeholder:x.getAttribute('placeholder'),aria:x.getAttribute('aria-label'),name:x.name||null,value:x.value||null,outer:x.outerHTML.slice(0,500)})),body:document.body.innerText.slice(-6000)})");throw new Error("Control not found: "+label+"; available controls="+JSON.stringify(controls));}
  };
  const click = async name => {
    const result=await evaluate(`(() => {const buttons=[...document.querySelectorAll('button')];const b=buttons.find(x=>x.innerText.trim().toLowerCase().includes(${JSON.stringify(name.toLowerCase())}));if(!b)return {ok:false,buttons:buttons.map(x=>({text:x.innerText.trim(),disabled:x.disabled,aria:x.getAttribute('aria-label')})),body:document.body?document.body.innerText.slice(-5000):null};b.click();return {ok:true,text:b.innerText.trim(),disabled:b.disabled}})()`);
    assert.equal(result.ok,true,"Button not found: "+name+"; WebView state="+JSON.stringify(result));
  };

  await send("Runtime.enable"); await send("Page.enable");
  const hookResult = await evaluate(`(() => { try { window.__jodivk={mediaId:"",render:null,csrf:[],fetchErrors:[],network:[]}; const originalFetch=window.fetch; if(typeof originalFetch!=="function") return "fetch-unavailable"; window.fetch=async (...args) => { let response; try { response=await originalFetch.apply(window,args); } catch(error) { const request=args[0]; let url="unavailable"; try { url=new URL(typeof request==="string"?request:request.url,location.href).href; } catch {} window.__jodivk.fetchErrors.push({url,method:((args[1]&&args[1].method)||(request&&request.method)||"GET").toUpperCase(),error:String(error),message:error&&error.message||null}); throw error; } try { const request=args[0]; const url=new URL(typeof request==="string"?request:request.url,location.href); const method=((args[1] && args[1].method) || (request && request.method) || "GET").toUpperCase(); if(url.pathname.includes("/api/media")) response.clone().text().then(body=>window.__jodivk.network.push({method,status:response.status,path:url.pathname,body:body.slice(0,1000)})).catch(error=>window.__jodivk.fetchErrors.push("media response read failed: "+String(error))); if(url.pathname.endsWith("/api/auth/csrf")) response.clone().json().then(data=>window.__jodivk.csrf.push({method,status:response.status,type:response.type,urlOrigin:(()=>{try{return new URL(response.url).origin}catch{return "unavailable"}})(),pathname:url.pathname,contentType:response.headers.get("content-type"),credentials:(args[1]&&args[1].credentials)||"default",hasCsrfToken:!!data&&typeof data.csrf_token==="string"&&data.csrf_token.length>0,sessionBound:!!data&&data.session_bound===true})).catch(error=>window.__jodivk.fetchErrors.push("csrf response JSON parse failed: "+String(error))); if(method==="POST" && url.pathname==="/api/projects") response.clone().json().then(data=>window.__jodivk.projectMutation={status:response.status,detail:data&&data.detail||null}).catch(()=>{window.__jodivk.projectMutation={status:response.status,detail:"unreadable response"};}); if(method==="POST" && url.pathname.endsWith("/media")) response.clone().json().then(data=>window.__jodivk.mediaId=data.id||"").catch(()=>{}); if(url.pathname.startsWith("/api/renders/") && !url.pathname.endsWith("/download")) response.clone().json().then(data=>{window.__jodivk.render=data;window.__jodivk.downloadUrl=new URL(data.download_url||('/api/renders/'+data.id+'/download'),response.url).href;}).catch(()=>{}); } catch(error) { window.__jodivk.hookError=String(error); } return response; }; return "hook-installed"; } catch(error) { return "hook-error: "+String(error); } })()`);
  assert.equal(hookResult,"hook-installed","Could not install WebView network observer: "+hookResult);
  await waitFor("document.body.innerText.includes('Sign in to continue')","sign-in screen");
  await setControl("Email",email); await setControl("Password","jodivk-android-ci-password-2026"); await click("Create account");
  await waitFor(`document.body.innerText.includes(${JSON.stringify(email)})`,"account creation");
  // React state can show the account immediately after registration. Verify
  // that Android WebView also retained the API's cross-origin session cookie.
  const session = await evaluate("(async()=>{const r=await fetch('/api/auth/me',{credentials:'include'});return {status:r.status,body:await r.clone().json().catch(()=>({}))}})()");
  assert.equal(session.status,200,"Android WebView did not retain the authenticated API session: "+JSON.stringify(session));
  await setControl("New project name","Android editor acceptance"); await click("Create project");
  await waitFor("document.body.innerText.includes('Project workspace') || !!document.querySelector('[role=alert]')","project creation or visible error");
  const workspaceState = await evaluate("({workspace:document.body.innerText.includes('Project workspace'),alerts:[...document.querySelectorAll('[role=alert]')].map(x=>x.innerText),csrf:window.__jodivk.csrf,projectMutation:window.__jodivk.projectMutation||null,fetchErrors:window.__jodivk.fetchErrors,body:document.body.innerText.slice(-3000)})");
  assert.equal(workspaceState.workspace,true,"Project did not open: "+JSON.stringify(workspaceState));
  const b64=readFileSync(source).toString("base64");
  const attached=await evaluate(`(() => {const i=document.querySelector('input[type=file]');if(!i)return false;const raw=atob(${JSON.stringify(b64)});const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));const file=new File([bytes],"android-fixture.webm",{type:"video/webm"});const dt=new DataTransfer();dt.items.add(file);i.files=dt.files;i.dispatchEvent(new Event("change",{bubbles:true}));return true})()`);
  assert.equal(attached,true,"Media file input not found");
  await waitFor("document.body.innerText.includes('Imported 1 of 1 files.')","media upload",90000);
  // The upload status is rendered before AssetLibrary's follow-up list request
  // finishes updating the shared TimelineComposer asset props. Wait for the
  // actual selectable media option, not just the optimistic upload message.
  await waitFor(`[...document.querySelectorAll('label')].some(label=>{const select=label.querySelector('select');return label.innerText.trim().startsWith('Video / image asset') && !!select && [...select.options].some(option=>option.textContent.toLowerCase().includes('android-fixture.webm'))})`,"uploaded video available in timeline asset picker",60000);
  const selectedAsset = await evaluate("(() => {const l=[...document.querySelectorAll('label')].find(x=>x.innerText.trim().startsWith('Video / image asset'));const s=l&&l.querySelector('select');if(!s||s.options.length<1)return {ok:false,label:l?l.innerText:null,options:s?s.options.length:0,choices:s?[...s.options].map(o=>({value:o.value,text:o.textContent.trim()})):[]};const choices=[...s.options].filter(o=>o.value);const option=choices.find(o=>o.textContent.toLowerCase().includes('android-fixture.webm'))||choices[0];if(!option)return {ok:false,label:l.innerText,options:s.options.length,choices:[...s.options].map(o=>({value:o.value,text:o.textContent.trim()}))};const d=Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value');if(d&&d.set)d.set.call(s,option.value);else s.value=option.value;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}));return {ok:s.value===option.value,value:s.value,selectedText:option.textContent.trim(),options:s.options.length,choices:choices.length}})()");
  assert.equal(selectedAsset.ok,true,"Could not select uploaded video asset: "+JSON.stringify(selectedAsset));
  await click("Add video clip +"); await waitFor("document.querySelectorAll('.track-clip.video').length===1","clip insertion");
  await waitFor("document.body.innerText.includes('All changes saved')","initial save");
  await setControl("Editing command","trim first 0.25 seconds then move clip 1 to 0.5 seconds"); await click("Create edit plan");
  await waitFor("document.body.innerText.includes('Prepared 2 ordered step(s) with 2 edit(s).')","edit plan");
  await click("Apply edits"); await waitFor("document.body.innerText.includes('All changes saved')","edited save");
  await evaluate("(function(){var e=document.querySelector('details.graph-preview summary');if(e)e.click()})()");
  let graph=JSON.parse(await evaluate("(function(){var e=document.querySelector('details.graph-preview pre');return e?e.innerText:'null'})()"));
  assert.ok(Math.abs(graph.clips[0].source_start-.25)<.02); assert.ok(Math.abs(graph.clips[0].duration-1.75)<.02); assert.ok(Math.abs(graph.clips[0].timeline_start-.5)<.02);
  // Keep the uploaded media ID from the persisted render graph before reload.
  // A reload creates a new JS context, so the temporary fetch observer is lost.
  const mediaId = graph.clips[0].media_id;
  assert.ok(mediaId,"Timeline graph did not contain the uploaded media ID");
  await send("Page.reload");
  await waitFor(`document.body.innerText.includes(${JSON.stringify(email)})`,"session after reload");
  // Session restoration and project-list loading are separate asynchronous
  // requests. Wait for the saved project card before attempting to reopen it.
  await waitFor(`[...document.querySelectorAll('.project-card')].some(card=>card.innerText.includes("Android editor acceptance") && !!card.querySelector("button.open-project"))`,"saved project card after reload",60000);
  await click("Open project"); await waitFor("document.body.innerText.includes('Project workspace')","reopened project");
  await waitFor("document.querySelectorAll('.track-clip.video').length===1","persisted clip");
  await evaluate("(function(){var e=document.querySelector('details.graph-preview summary');if(e)e.click()})()");
  graph=JSON.parse(await evaluate("(function(){var e=document.querySelector('details.graph-preview pre');return e?e.innerText:'null'})()"));
  assert.ok(Math.abs(graph.clips[0].source_start-.25)<.02,"source trim not persisted");
  assert.ok(Math.abs(graph.clips[0].timeline_start-.5)<.02,"clip position not persisted");
  await click("Advanced JSON");
  await setControl("Render graph (JSON)",JSON.stringify({clips:[{media_id:mediaId,source_start:0,duration:1,timeline_start:0}],audio_clips:[],captions:[],width:640,height:360,frame_rate:24,video_bitrate:"2M"}));
  // Page.reload replaced the document JS context, including the earlier fetch observer.
  // Reinstall a render-only observer in the reopened project before starting export.
  const renderHook = await evaluate("(() => { window.__jodivk={render:null}; const originalFetch=window.fetch; if(typeof originalFetch!==\"function\") return false; window.fetch=async (...args) => { const response=await originalFetch.apply(window,args); try { const request=args[0]; const url=new URL(typeof request===\"string\"?request:request.url,location.href); if(url.pathname.startsWith(\"/api/renders/\") && !url.pathname.endsWith(\"/download\")) response.clone().json().then(data=>{window.__jodivk.render=data;window.__jodivk.downloadUrl=new URL(data.download_url||('/api/renders/'+data.id+'/download'),response.url).href;}).catch(()=>{}); } catch {} return response; }; return true; })()");
  assert.equal(renderHook,true,"Could not install post-reload render observer");
  // Graph validation and the render panel update asynchronously in the WebView.
  // Wait for the real enabled action instead of racing React's state update.
  await waitFor(`[...document.querySelectorAll('button')].some(button=>button.innerText.trim().toLowerCase().includes('start export') && !button.disabled)`,"enabled Start export action after graph validation",30000);
  await click("Start export"); await waitFor("window.__jodivk.render && window.__jodivk.render.status==='completed'","MP4 render",90000);
  const render=await evaluate("window.__jodivk.render");
  const downloadUrl=await evaluate("window.__jodivk.downloadUrl");
  assert.ok(typeof downloadUrl==="string" && downloadUrl.startsWith("https://"),"Render API did not provide an absolute HTTPS download URL: "+String(downloadUrl));
  const downloadResult=await evaluate(`(async url=>{const r=await fetch(url,{credentials:'include'});const type=r.headers.get('content-type')||'';if(!r.ok)throw new Error('MP4 download HTTP '+r.status+' from '+r.url);if(!type.toLowerCase().startsWith('video/mp4'))throw new Error('Expected video/mp4 but received '+type+' from '+r.url);const b=new Uint8Array(await r.arrayBuffer());let s='';for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode(...b.subarray(i,i+32768));return {encoded:btoa(s),bytes:b.length,url:r.url,type}})(${JSON.stringify(downloadUrl)})`);
  assert.ok(downloadResult.bytes>0,"MP4 download returned an empty body");
  assert.ok(downloadResult.url.startsWith(new URL(downloadUrl).origin),"MP4 download redirected to an unexpected origin");
  const bytes=Buffer.from(downloadResult.encoded,"base64"); writeFileSync(output,bytes);
  assert.equal(bytes.toString("ascii",4,8),"ftyp","Export is not MP4");
  const probe=JSON.parse(execFileSync("ffprobe",["-v","error","-select_streams","v:0","-show_entries","stream=codec_name","-show_entries","format=duration","-of","json",output],{encoding:"utf8"}));
  assert.equal(probe.streams && probe.streams[0] && probe.streams[0].codec_name,"h264"); assert.ok(Number(probe.format && probe.format.duration)>.8);
  console.log("PASS: Android WebView registration, upload, timeline editing, persistence and real MP4 export");
} finally {
  try{unlinkSync(source)}catch{} try{unlinkSync(output)}catch{}
  if(socket&&socket.readyState===WebSocket.OPEN)socket.close();
}
