// Offline React-compatible render harness: verifies display/controls, not a full browser.
const assert=require('assert');
const fs=require('fs');
const vm=require('vm');
const ts=require('/usr/local/slides_js/node_modules/typescript');
const path=require('path');
const p=path.resolve(__dirname,'../../frontend/src/StudyFlow.jsx');
const src=fs.readFileSync(p,'utf8');
const f=ts.createSourceFile(p,src,ts.ScriptTarget.Latest,true,ts.ScriptKind.JSX);
assert.equal(f.parseDiagnostics.length,0,'JSX syntax should parse');
const compiled=ts.transpileModule(src,{fileName:p,compilerOptions:{jsx:ts.JsxEmit.React, target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS},reportDiagnostics:true});
assert.equal((compiled.diagnostics||[]).length,0);
class Component {constructor(props){this.props=props;this.state={}} setState(next,callback){this.state={...this.state,...(typeof next==='function'?next(this.state):next)};if(callback)callback()}}
const React={Component,createElement:(type,props,...children)=>({type,props:props||{},children})};
const sandboxModule={exports:{}};
vm.runInNewContext(compiled.outputText, {module:sandboxModule,exports:sandboxModule.exports,sessionStorage:{getItem:()=>''},window:{}, console}, {filename:p});
const App=sandboxModule.exports.default(React);
function elements(node, accum=[]){if(node==null || node===false)return accum;if(Array.isArray(node)){node.forEach(c=>elements(c,accum));return accum}if(typeof node!=='object')return accum;accum.push(node);elements(node.children,accum);return accum}
function visibleText(node){if(typeof node==='string'||typeof node==='number')return String(node);if(!node||typeof node!=='object')return '';return (node.children||[]).map(visibleText).join('')}
for(const count of [3,20]){
 const a=new App({});a.state={...a.state,quizCurrent:{attempt_id:'x',mode:'mock_exam',actual_count:count,questions:Array.from({length:count},(_,i)=>({id:'q'+i,kind:'single_choice',question:'Unique Question '+(i+1),options:['A','B','C','D'],provenance:'synthetic_curated_v141'}))},quizFeedback:{},quizQuestionIndex:0};
 for(let i=0;i<count;i++){
  const e=elements(a.renderActiveQuiz());
  const q=e.filter(n=>n.type==='h3'&&visibleText(n).includes('Unique Question'));
  assert.deepStrictEqual(q.map(visibleText),['Unique Question '+(i+1)],'render exactly current question');
  const buttons=e.filter(n=>n.type==='button');
  const submit=buttons.find(n=>visibleText(n).startsWith('Submit '));
  const next=buttons.find(n=>visibleText(n).includes('Next Question'));
  if(i<count-1){assert(!submit,'no early Submit'); assert(next,'must show Next');next.props.onClick()}
  else {assert(submit,'show Submit on last question');assert(!next,'no Next after last question')}
  assert.equal(a.state.quizQuestionIndex,i===count-1?count-1:i+1);
 }
 console.log(`PASS: ${count} question wizard renders each unique item and Submit only at the end`)
}
