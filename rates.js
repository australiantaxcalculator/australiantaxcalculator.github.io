/* ===== Australian tax rates and thresholds =====
   The only file that normally needs editing when the ATO changes a figure.
   Each group names the ATO page it comes from (see scripts/watchlist.json).
   When you change a figure: edit it below, set RATES_UPDATED to now, and add a line to the top of RATE_CHANGES.
   The page shows both automatically. Monthly check results are written separately to log.js. */
const RATES_UPDATED='2026-12-13T21:00:00+11:00';  // when a person last edited or confirmed these figures
const RATE_CHANGES=[   // newest first: [date, what changed, ATO source]
 ['2026-12-13','Reportable fringe benefits now counted only when their taxable value is over $2,000','ato.gov.au reportable fringe benefits'],
 ['2026-12-13','Corrected foreign resident withholding (scale 3) to the published ATO coefficients; added 2025-26 withholding (Schedule 1 and Schedule 8), Medicare exemption scales 5 and 6, seniors and pensioners tax offset; confirmed 2025-26 surcharge thresholds','ato.gov.au Schedule 1, Schedule 8, SAPTO, Medicare levy surcharge'],
 ['2026-12-12','Added low income super tax offset (LISTO): up to $500 when adjusted taxable income is $37,000 or less','ato.gov.au government contributions'],
 ['2026-12-12','Added HELP marginal repayment bands, Medicare low-income and family thresholds, PAYG Schedule 1 and Schedule 8 coefficients, working holiday maker rates','ato.gov.au tax rates and codes'],
 ['2026-12-12','Added $1,000 standard deduction for work expenses from 2026-27','ato.gov.au claiming deductions'],
 ['2026-12-06','Added carry-forward concessional caps 2020-21 to 2025-26','ato.gov.au contributions caps'],
 ['2026-12-06','Added super guarantee 12%, concessional cap $32,500, maximum contribution base $270,830, Division 293 $250,000','ato.gov.au key super rates'],
 ['2026-12-06','Initial resident rates 2025-26 and 2026-27 (15% bottom rate from 1 July 2026), foreign resident rates, Medicare levy surcharge','ato.gov.au tax rates']
];
const STD_DED=1000;                 // standard deduction for work expenses, from 2026-27
const MEDICARE_RATE=.02;            // Medicare levy
const CONTRIB_TAX=.15;              // tax on concessional super contributions in the fund
const D293_RATE=.15;                // Division 293 rate (threshold D293 below)
const MLS_KID=1500;                 // surcharge family threshold increase per child after the first
const LITO={max:700,t1:37500,t2:45000,r1:.05,mid:325,r2:.015,end:66667}; // low income tax offset
const LISTO={thresh:37000,max:500}; // low income super tax offset
// Resident, foreign resident (f) and working holiday maker (w) brackets: [upper limit, rate]
const B={r2027:[[18200,0],[45000,.15],[135000,.30],[190000,.37],[Infinity,.45]],
 r2026:[[18200,0],[45000,.16],[135000,.30],[190000,.37],[Infinity,.45]],
 f:[[135000,.30],[190000,.37],[Infinity,.45]],
 w:[[45000,.15],[135000,.30],[190000,.37],[Infinity,.45]]};
const CAP={2027:32500,2026:30000,2025:30000,2024:27500,2023:27500,2022:27500,2021:25000};
const MCB={2027:270830,2026:250000}, D293=250000;
const HELP={2027:[69528,129717,9028,186050],2026:[67000,125000,8700,179285]};
const MLS_S={2027:105000,2026:101000}, MLS_T={2027:[123000,164000],2026:[118000,158000]};
// Medicare low-income thresholds: lo/hi single, fam + kid per child; s* = for people entitled to SAPTO.
// 2026-27 figures aren't published yet (usually set in the following May Budget): 2025-26 figures are used provisionally.
const ML={2026:{lo:28011,hi:35013,fam:47238,kid:4338,slo:44268,shi:55335,sfam:61623},
 2027:{lo:28011,hi:35013,fam:47238,kid:4338,slo:44268,shi:55335,sfam:61623,provisional:true}};
// Seniors and pensioners tax offset (single): maximum, shading-out threshold, cut-out threshold; reduces by 12.5c per $1
const SAPTO={2026:{max:2230,sh:34919,cut:52759},2027:{max:2230,sh:36034,cut:53874},rate:.125};
const PB={pbi:15900,hos:9010}, GU=1.8868;   // packaging caps; FBT type 2 gross-up rate
const RFB_MIN=2000;                  // fringe benefits are reported only when taxable value is over $2,000 (FBT year)
// PAYG withholding, weekly coefficients [earnings less than, a, b]: y = a*x - b
// s1 no tax-free threshold, s2 tax-free threshold, s3 foreign resident, s5 full / s6 half Medicare exemption,
// lT / lN study loan component with / without tax-free threshold (Schedule 8, marginal repayment system).
// 2025-26 s5/s6 are derived from s2 (2% / 1% less) as an estimate.
const WH={
 2027:{s1:[[188,.15,.15],[371,.2084,11.0185],[515,.179,.1066],[932,.3227,74.1674],[2246,.32,71.6508],[3303,.39,228.8816],[Infinity,.47,493.1893]],
  s2:[[362,0,0],[538,.15,54.3462],[673,.25,108.2135],[721,.17,54.3473],[865,.179,60.8377],[1282,.3227,185.1935],[2596,.32,181.7319],[3653,.39,363.4627],[Infinity,.47,655.7704]],
  s3:[[2596,.30,.30],[3653,.37,181.7308],[Infinity,.45,474.0385]],
  s5:[[362,0,0],[721,.15,54.3462],[865,.159,60.8365],[1282,.3027,185.1923],[2596,.30,181.7308],[3653,.37,363.4615],[Infinity,.45,655.7692]],
  s6:[[362,0,0],[721,.15,54.3462],[865,.159,60.8365],[908,.3027,185.1923],[1135,.3527,230.6135],[1282,.3127,185.1923],[2596,.31,181.7308],[3653,.38,363.4615],[Infinity,.46,655.7692]],
  lT:[[1337,0,0],[2494,.15,200.5615],[3577,.17,250.4527],[Infinity,.10,0]],
  lN:[[987,0,0],[2144,.15,148.0615],[2727,.17,190.9527],[Infinity,.10,0]]},
 2026:{s1:[[150,.16,.16],[371,.2117,7.755],[515,.189,-.6702],[932,.3227,68.2367],[2246,.32,65.7202],[3303,.39,222.951],[Infinity,.47,487.2587]],
  s2:[[361,0,0],[500,.16,57.8462],[625,.26,107.8462],[721,.18,57.8462],[865,.189,64.3365],[1282,.3227,180.0385],[2596,.32,176.5769],[3653,.39,358.3077],[Infinity,.47,650.6154]],
  s3:[[2596,.30,.30],[3653,.37,181.7308],[Infinity,.45,474.0385]],
  s5:[[361,0,0],[721,.16,57.8462],[865,.169,64.3365],[1282,.3027,180.0385],[2596,.30,176.5769],[3653,.37,358.3077],[Infinity,.45,650.6154]],
  s6:[[361,0,0],[721,.16,57.8462],[865,.179,64.3365],[1282,.3127,180.0385],[2596,.31,176.5769],[3653,.38,358.3077],[Infinity,.46,650.6154]],
  lT:[[1288,0,0],[2403,.15,193.2693],[3447,.17,241.3462],[Infinity,.10,0]],
  lN:[[938,0,0],[2053,.15,140.7692],[2597,.17,181.8461],[Infinity,.10,0]]}};
