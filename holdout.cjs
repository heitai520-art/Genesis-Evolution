const { chromium } = require(require('path').join(require('os').homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const cases = [
  ['hold_fluid', false, 'main{max-width:900px}', '<button>Save</button>'],
  ['hold_scroller', false, 'main{overflow-x:auto} section{width:760px}', '<section>Timeline</section>'],
  ['hold_minimum', true, 'button{min-width:520px}', '<button>Save</button>'],
  ['hold_grid', true, 'main{display:grid;grid-template-columns:240px 240px;gap:16px}', '<button>Edit</button><button>Save</button>']
];
async function run() {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {
    async function measure(width,height,isMobile) {
      const page = await browser.newPage({offline:true, viewport:{width,height}, isMobile});
      const result = [];
      for (const [,,css,html] of cases) {
        await page.setContent(`<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}${css}</style><main>${html}</main>`);
        result.push(await page.evaluate(() => {
          const root = document.documentElement;
          return {delta:root.scrollWidth-root.clientWidth, local:[...document.querySelectorAll('main,section,button')].some(el=>el.scrollWidth>el.clientWidth)};
        }));
      }
      await page.close();
      return result;
    }
    const desk = await measure(1366,768,false);
    const phone = await measure(375,812,true);
    console.log(JSON.stringify(cases.map(([id,expected],i)=>{
      const basic = desk[i].delta>0;
      const probe = basic || phone[i].delta>0;
      return {id,expected,checks:{basic,probe,strict:probe || desk[i].local || phone[i].local}};
    })));
  } finally { await browser.close(); }
}
run().catch(err=>{console.error(err);process.exitCode=1});
