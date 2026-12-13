// Sanity checks run before any automatic rate update is proposed. Exit code 1 = something looks wrong.
const fs=require('fs'),path=require('path');
const {B,HELP,MLS_S,MLS_T,CAP,MCB,ML,SAPTO,D293,STD_DED,LISTO}=new Function(fs.readFileSync(path.resolve(__dirname,process.env.RATES||'../rates.js'),'utf8')+';return {B,HELP,MLS_S,MLS_T,CAP,MCB,ML,SAPTO,D293,STD_DED,LISTO}')();
const errs=[],ok=(c,m)=>{if(!c)errs.push(m)};
const yrs=Object.keys(B).filter(k=>/^r\d{4}$/.test(k)).map(k=>+k.slice(1));
for(const [k,br] of Object.entries(B)){let lo=-1;for(const[hi,r]of br){ok(hi>lo,`${k}: brackets must increase`);ok(r>=0&&r<=.6,`${k}: rate ${r} out of range`);lo=hi}ok(br[br.length-1][0]===Infinity,`${k}: last bracket must be open-ended`)}
for(const y of yrs){const br=B['r'+y];ok(br[0][0]>=15000&&br[0][0]<=30000,`r${y}: tax-free threshold ${br[0][0]} looks wrong`);
 for(let i=1;i<br.length;i++)ok(br[i][1]>=br[i-1][1],`r${y}: rates should not fall as income rises`)}
for(const[y,h]of Object.entries(HELP)){ok(h[0]>40000&&h[0]<h[1]&&h[1]<h[3],`HELP ${y}: thresholds out of order`);ok(Math.abs(h[2]-(h[1]-h[0])*.15)<5,`HELP ${y}: second-band base should be 15% of the first band`)}
for(const[y,v]of Object.entries(MLS_S)){ok(v>80000&&v<MLS_T[y][0]&&MLS_T[y][0]<MLS_T[y][1],`MLS ${y}: thresholds out of order`)}
for(const[y,v]of Object.entries(CAP))ok(v>=25000&&v<=45000,`CAP ${y}: ${v} out of range`);
for(const[y,v]of Object.entries(MCB))ok(v>200000&&v<400000,`MCB ${y}: ${v} out of range`);
for(const[y,m]of Object.entries(ML))ok(m.lo<m.hi&&m.slo<m.shi&&m.lo>15000,`ML ${y}: thresholds out of order`);
for(const[y,s]of Object.entries(SAPTO))if(/^\d{4}$/.test(y))ok(s.sh<s.cut&&s.max>1000&&Math.abs(s.cut-(s.sh+s.max/SAPTO.rate))<2,`SAPTO ${y}: cut-out should equal shading-out + max/12.5%`);
ok(D293>=200000&&D293<=400000,'D293 out of range');ok(STD_DED>0&&STD_DED<=5000,'STD_DED out of range');ok(LISTO.thresh>30000&&LISTO.max<=1000,'LISTO out of range');
// a known result that must not change unless the 2025-26 rates themselves change
const bt=(ti,br)=>{let t=0,lo=0;for(const[hi,r]of br){if(ti>lo)t+=(Math.min(ti,hi)-lo)*r;lo=hi}return t};
ok(Math.round(bt(50000,B.r2026))===5788,'2025-26 tax on $50,000 should be $5,788');
if(errs.length){console.error('Sanity check failed:\n- '+errs.join('\n- '));process.exit(1)}
console.log('Sanity check passed for years',yrs.join(', '));
