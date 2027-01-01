// Exact read-only reuse of production learnCore.js to dump 29 features up to 2026-12-14

const E='/workspace/banma_confidence_backtest_2023_2026/engine/';
const {featureVec,finScore,moistBucket,winStreak,isGradeRace,FEATURE_NAMES,LAMBDA}=await import(E+'learnCore.js');
const {isMemrobo}=await import(E+'memrobo.js');
const {setMeasuredMoisture}=await import(E+'moisture.js');
const GRADE=JSON.parse(fs.readFileSync(E+'data/grade_races.json'));
const races=JSON.parse(fs.readFileSync('/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/canonical_races_20261214.json'));
races.sort((a,b)=>a.race_id<b.race_id?-1:1);
const key=e=>String(e.name).normalize('NFKC').replace(/[\s\u3000]/g,'')+'|'+e.birth_date;
const hist=new Map(),jW=new Map(),jC=new Map();let lastM=null;const out=[];
const byDay={};for(const r of races)(byDay[r.date]||=[]).push(r);
for(const d of Object.keys(byDay).sort()){
 const pend=[];
 for(const r of byDay[d]){
  const mpre=(lastM??1.6);
  setMeasuredMoisture(mpre);const n=r.entries.length,g=isGradeRace(r.race_id,r.name,GRADE);
  for(const e of r.entries){const h=hist.get(key(e))||[],jk=e.jockey,jw=jW.get(jk)||[];
   const {finish,status,...known}=e;
   const x=featureVec(known,r.race_id,n,{jockeyCount:jC.get(jk)||0,jockey:jk,hist:h,jockeyWins:jw,isGrade:g});
   out.push({rid:r.race_id,d,u:e.umaban,mem:isMemrobo(e)?1:0,x:x.map(v=>Number.isNaN(v)?null:v),y:Number.isInteger(finish)?finScore(finish,n):null,fin:Number.isInteger(finish)?finish:null,hs:winStreak(h.map(v=>v.y===1)),pf:h.length?x[12]:null,m:mpre});
   if(Number.isInteger(finish))pend.push({k:key(e),jk,y:finScore(finish,n),mb:moistBucket(mpre),sl:e.sled_weight,w:finish===1?1:0});
  }
  lastM=r.moisture;
 }
 for(const p of pend){if(p.jk){jC.set(p.jk,(jC.get(p.jk)||0)+1);const a=jW.get(p.jk)||[];a.push(p.w);jW.set(p.jk,a)}
  const h=hist.get(p.k)||[];h.push({y:p.y,jk:p.jk,mb:p.mb,sl:p.sl==null?null:+p.sl});hist.set(p.k,h)}
}
fs.writeFileSync('/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/horse_rows_20261214.json',JSON.stringify({features:FEATURE_NAMES,lambda:LAMBDA,rows:out}));
console.log('rows',out.length,'races',races.length,'lambda',LAMBDA,'max_date',out[out.length-1].d);
