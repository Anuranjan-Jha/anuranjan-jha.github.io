/* Offline privacy tests: no network traffic or real analytics counts. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const script = fs.readFileSync(process.argv[2], 'utf8');
const KEY = 'academic-analytics-consent:v1';
function harness({saved=null,gpc=false,dnt=null,storageFailure=false,writeFailure=false,host='anuranjan-jha.github.io',source=script}={}) {
  const calls=[], timers=new Map(), listeners={}, docs={}, nodes={};
  const data = new Map(saved ? [[KEY,saved]] : []);
  data.set('academic-theme','dark'); data.set('aj-ambc-guide:annotations:v1','[{"note":"private"}]');
  function element(tag) { return {tag, hidden:false, attrs:{}, children:[], events:{},
    setAttribute(k,v){this.attrs[k]=v}, addEventListener(k,v){this.events[k]=v},
    append(...items){this.children.push(...items)}, click(){if(!this.disabled)this.events.click?.()},
    set id(v){this._id=v;nodes[v]=this},get id(){return this._id}
  }; }
  for (const id of ['analytics-allow','analytics-decline','analytics-status']) { const n=element('button');n.id=id; }
  const doc={hidden:false, head:{appendChild(){}}, body:{appendChild(){}},createElement:element,
    getElementById(id){return nodes[id]||null},addEventListener(k,fn){docs[k]=fn}};
  let counterId=0;
  const ctx={location:{hostname:host,pathname:'/publications/p-example/index.html',search:'?private=query',hash:'#notes'},
    navigator:{globalPrivacyControl:gpc,doNotTrack:dnt},window:{addEventListener(k,fn){listeners[k]=fn}},
    document:doc,localStorage:{
      getItem(k){if(storageFailure)throw Error('denied');return data.get(k)||null},
      setItem(k,v){if(storageFailure||writeFailure)throw Error('denied');data.set(k,v)}
    },AbortController,fetch:(url,opts)=>{calls.push({url,opts});return Promise.resolve({ok:true,json:async()=>({count:'27'})})},
    setInterval(fn){timers.set(++counterId,fn);return counterId},clearInterval(i){timers.delete(i)},
    encodeURIComponent,console};
  vm.runInNewContext(source,ctx);
  return {calls,timers,listeners,docs,nodes,data};
}
async function main() {
  const fresh=harness();assert.equal(fresh.calls.length,0);assert.equal(fresh.timers.size,0);
  fresh.nodes['analytics-decline'].click();assert.equal(fresh.calls.length,0);assert.equal(fresh.data.get(KEY),'decline');
  fresh.nodes['analytics-allow'].click();assert.equal(fresh.calls.length,2);assert.equal(fresh.data.get(KEY),'allow');
  assert.match(fresh.calls[0].url,/\/count\?p=%2Fpublications%2Fp-example%2F$/);
  for (const {opts} of fresh.calls) {assert.equal(opts.credentials,'omit');assert.equal(opts.referrerPolicy,'no-referrer');}
  await new Promise(resolve=>setImmediate(resolve));assert.equal(fresh.nodes['academic-site-visits'].hidden,false);
  fresh.nodes['analytics-decline'].click();assert.equal(fresh.timers.size,0);assert.equal(fresh.nodes['academic-site-visits'].hidden,true);
  assert.ok(fresh.calls.every(c=>c.opts.signal.aborted));
  assert.equal(fresh.data.get('academic-theme'),'dark');assert.equal(fresh.data.get('aj-ambc-guide:annotations:v1'),'[{"note":"private"}]');
  fresh.nodes['analytics-allow'].click();assert.equal(fresh.calls.length,3); // Refresh only; do not double count.
  fresh.data.set(KEY,'decline');fresh.listeners.storage({key:KEY});assert.equal(fresh.timers.size,0);assert.equal(fresh.nodes['academic-site-visits'].hidden,true);
  const returning=harness({saved:'allow'});assert.equal(returning.calls.length,2);
  returning.nodes['analytics-decline'].click();await new Promise(resolve=>setImmediate(resolve));assert.equal(returning.nodes['academic-site-visits'].hidden,true);
  for (const options of [{saved:'decline'},{saved:'allow',gpc:true},{saved:'allow',dnt:'1'},{saved:'allow',storageFailure:true},{saved:'allow',host:'localhost'}]) {
    const h=harness(options);assert.equal(h.calls.length,0);assert.equal(h.timers.size,0);
  }
  const failure=harness({writeFailure:true});failure.nodes['analytics-allow'].click();assert.equal(failure.calls.length,0);
  const missing=harness({saved:'allow',source:script.replace(/const base = "[^"]*";/,'const base = "";')});assert.equal(missing.calls.length,0);
  console.log('Privacy tests passed: no requests without consent; opt-in, withdrawal, cross-tab storage, blocked storage, DNT/GPC, host and disabled configuration.');
}
main().catch(e=>{console.error(e);process.exitCode=1});
