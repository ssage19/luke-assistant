const fs=require('fs');const src=fs.readFileSync('D:/LUKE/eval/handsfree_build/work/page_new.js','utf8');
const m=src.match(/const TELL_WORDS=(\/.*\/i);/);const re=eval(m[1]);
const yes=['tell Heron Yard to stop','answer that','send uh that to The Anchored','try again','let Heron Yard know the varnish came','let them know','reply to it','pass that on to Yarrow Panel','ask Yarrow Panel for the total'];
const no=['how is Heron Yard doing?','what is Heron Yard asking?','let me know how Heron Yard is doing','open Heron Yard','what did Heron Yard say?','is The Anchored finished?'];
let bad=0;for(const s of yes) if(!re.test(s)){bad++;console.log('FAIL should pass:',s);} for(const s of no) if(re.test(s)){bad++;console.log('FAIL should not pass:',s);}
console.log((yes.length+no.length-bad)+' passed, '+bad+' failed');
