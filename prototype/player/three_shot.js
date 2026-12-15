const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:700,height:1000}});p.on('pageerror',e=>console.log('ERR',e.message));
const [f,env,v,out,bg]=process.argv.slice(2);
await p.goto(`http://localhost:8792/gt3.html?f=${f}&env=${env}&v=${v}&bg=${bg||"dusk"}&rimi=${process.env.RIMI||3.2}`);await p.waitForFunction('window.__d',null,{timeout:90000});await p.screenshot({path:out});await b.close()})();
