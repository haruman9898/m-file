// claude.ai 風の制限(CSP)をかけて確認する: node three/check_artifact.cjs <build_artifact.py の出力> <画像の接頭辞>
const http=require('http'),fs=require('fs'),path=require('path');
const {chromium}=require(process.env.PLAYWRIGHT_DIR||'/opt/node22/lib/node_modules/playwright');
const [art,out]=process.argv.slice(2);
const lib=path.join(__dirname,'..','node_modules','three');
const csp="default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'unsafe-inline'; img-src data: blob:; connect-src 'self'";
const s=http.createServer((q,r)=>{let f=path.join(art,q.url.split('?')[0]);if(f.endsWith('/'))f+='index.html';
 if(!fs.existsSync(f)){r.statusCode=404;return r.end()}r.setHeader('content-security-policy',csp);
 r.setHeader('content-type',f.endsWith('.html')?'text/html':f.endsWith('.js')?'text/javascript':'application/json');fs.createReadStream(f).pipe(r)}).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const p=await b.newPage({viewport:{width:390,height:844}});const errs=[];
 p.on('pageerror',e=>{if(!/WebAssembly\.instantiate/.test(e.message))errs.push(e.message)});p.on('console',m=>{if(['error','warning'].includes(m.type())&&!/GPU stall|swiftshader|WebAssembly\.instantiate/i.test(m.text()))errs.push(m.text())});
 await p.route('https://cdn.jsdelivr.net/**',rt=>rt.fulfill({path:path.join(lib,new URL(rt.request().url()).pathname.replace(/^\/npm\/three@[^/]+/,'')),contentType:'text/javascript',headers:{'access-control-allow-origin':'*'}}));
 await p.goto(`http://127.0.0.1:${s.address().port}/`);await p.waitForFunction(()=>window.app,null,{timeout:90000});await p.waitForTimeout(1500);
 await p.screenshot({path:out+'_game.png'});
 await p.click('#variant');await p.waitForFunction(()=>document.getElementById('info').textContent.startsWith('高精細'),null,{timeout:120000});await p.waitForTimeout(1500);
 await p.screenshot({path:out+'_high.png'});
 console.log('errors',errs.length,errs.slice(0,8));if(errs.length)process.exitCode=1;await b.close();s.close()})
