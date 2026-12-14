const path=require('node:path')
const {chromium}=require(path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'))
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try {
  const page=await browser.newPage({offline:true})
  const rows=[]
  // Labels reflect the declared layout contract, independent of measurements.
  for (const [id,css,expected] of [
   ['grid','grid-template-columns:440px 440px',true],
   ['sidebar','min-width:510px',true],
   ['flexible','grid-template-columns:1fr 2fr',false],
   ['bounded','max-width:790px',false]]) {
   await page.setContent(`<!doctype html><style>body{margin:0}main{display:grid;${css}}</style><main><div>Alpha</div><div>Beta</div></main>`)
   const bad=[]
   for(const width of [1366,375]){
    await page.setViewportSize({width,height:800})
    bad.push(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))
   }
   const strict=await page.evaluate(()=>document.querySelector('main').clientWidth>=innerWidth)
   rows.push({id:'train_web_'+id,expected,checks:{basic:bad[0],probe:bad.some(Boolean),strict}})
  }
  console.log(JSON.stringify(rows))
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
