/* ===== Australian tax rates and thresholds =====
   The only file that normally needs editing when the ATO changes a figure.
   Each group names the ATO page it comes from (see scripts/watchlist.json).
   When you change a figure: edit it below, set RATES_UPDATED to now, and add a line to the top of RATE_CHANGES.
   The page shows both automatically. Monthly check results are written separately to log.js. */
const RATES_UPDATED='2026-12-13T21:00:00+11:00';  // when a person last edited or confirmed these figures
const RATE_CHANGES=[   // newest first: [date, what changed, ATO source]
 ['2026-12-13','Each figure now links to its ATO page (see Sources). No rate values changed','ato.gov.au (all source pages)'],
 ['2026-12-13','Added genuine redundancy tax-free limits, ETP caps and rates, private health insurance rebate rates, couples seniors offset, small business income tax offset','ato.gov.au ETP rates, PHI rebate, SAPTO, small business offset'],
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
const SAPTO={2026:{max:2230,sh:34919,cut:52759},2027:{max:2230,sh:36034,cut:53874},rate:.125,
 // couples (each partner) and illness-separated couples; 2026-27 figures not yet on ato.gov.au, so 2025-26 used provisionally
 couple:{2026:{max:1602,sh:30994,cut:43810},2027:{max:1602,sh:30994,cut:43810,provisional:true}},
 illness:{2026:{max:2040,sh:33732,cut:50052},2027:{max:2040,sh:33732,cut:50052,provisional:true}}};
const PB={pbi:15900,hos:9010}, GU=1.8868;   // packaging caps; FBT type 2 gross-up rate
const RFB_MIN=2000;
// Termination: genuine redundancy tax-free limit (base + per complete year of service), ETP cap, whole-of-income cap
const GR={2027:{base:13598,yr:6801},2026:{base:13100,yr:6552}};
const ETP={cap:{2027:270000,2026:260000},whole:180000,preserved:.17,under:.32,top:.47,presAge:60};
// Private health insurance rebate %: [base, tier1, tier2, tier3] by age of oldest person covered (u65, a65 = 65-69, a70 = 70+)
// jul = 1 July to 31 March, apr = 1 April to 30 June. 2026-27 April rates aren't published until March 2027: July rates used.
const PHI={2027:{jul:{u65:[24.118,16.079,8.038,0],a65:[28.139,20.098,12.058,0],a70:[32.158,24.118,16.079,0]},aprProvisional:true},
 2026:{jul:{u65:[24.288,16.192,8.095,0],a65:[28.337,20.240,12.143,0],a70:[32.385,24.288,16.192,0]},apr:{u65:[24.118,16.079,8.038,0],a65:[28.139,20.098,12.058,0],a70:[32.158,24.118,16.079,0]}}};
const SBITO={rate:.16,max:1000,turnover:5000000};   // small business income tax offset                  // fringe benefits are reported only when taxable value is over $2,000 (FBT year)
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
// ATO page for each figure, and the date it was last checked against that page (c)
const SRC={
 tax:{t:"Tax rates \u2013 Australian residents",u:"https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents",c:'2026-12-13'},
 taxf:{t:"Tax rates \u2013 foreign residents",u:"https://www.ato.gov.au/tax-rates-and-codes/tax-rates-foreign-residents",c:'2026-12-13'},
 whm:{t:"Schedule 15 \u2013 working holiday makers",u:"https://www.ato.gov.au/tax-rates-and-codes/schedule-15-tax-table-for-working-holiday-makers",c:'2026-12-13'},
 lito:{t:"Low income tax offset",u:"https://www.ato.gov.au/individuals-and-families/income-deductions-offsets-and-records/tax-offsets/low-income-tax-offset",c:'2026-12-13'},
 std:{t:"Claiming deductions (standard deduction)",u:"https://www.ato.gov.au/individuals-and-families/income-deductions-offsets-and-records/deductions-you-can-claim/claiming-deductions",c:'2026-12-13'},
 med:{t:"Medicare levy reduction for low-income earners",u:"https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/medicare-levy/medicare-levy-reduction/medicare-levy-reduction-for-low-income-earners",c:'2026-12-13'},
 medfam:{t:"Medicare levy reduction \u2013 family income",u:"https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/medicare-levy/medicare-levy-reduction/medicare-levy-reduction-family-income",c:'2026-12-13'},
 medex:{t:"Medicare levy exemption",u:"https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/medicare-levy/medicare-levy-exemption/medical-exemption-from-medicare-levy",c:'2026-12-13'},
 mls:{t:"Medicare levy surcharge thresholds and rates",u:"https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/medicare-levy-surcharge/medicare-levy-surcharge-income-thresholds-and-rates",c:'2026-12-13'},
 phi:{t:"Private health insurance rebate rates",u:"https://www.ato.gov.au/individuals-and-families/medicare-and-private-health-insurance/private-health-insurance-rebate/income-thresholds-and-rates-for-the-private-health-insurance-rebate",c:'2026-12-13'},
 help:{t:"Study and training loan repayment thresholds",u:"https://www.ato.gov.au/tax-rates-and-codes/study-and-training-support-loans-rates-and-repayment-thresholds",c:'2026-12-13'},
 sg:{t:"Super guarantee",u:"https://www.ato.gov.au/tax-rates-and-codes/key-superannuation-rates-and-thresholds/super-guarantee",c:'2026-12-13'},
 mcb:{t:"Maximum contribution base",u:"https://www.ato.gov.au/businesses-and-organisations/super-for-employers/paying-super-on-payday/what-payments-are-qualifying-earnings/maximum-contributions-base",c:'2026-12-13'},
 cap:{t:"Contributions caps",u:"https://www.ato.gov.au/tax-rates-and-codes/key-superannuation-rates-and-thresholds/contributions-caps",c:'2026-12-13'},
 d293:{t:"Division 293 tax",u:"https://www.ato.gov.au/individuals-and-families/super-for-individuals-and-families/super/growing-and-keeping-track-of-your-super/caps-limits-and-tax-on-super-contributions/division-293-tax-on-concessional-contributions-by-high-income-earners",c:'2026-12-13'},
 listo:{t:"Low income super tax offset",u:"https://www.ato.gov.au/individuals-and-families/super-for-individuals-and-families/super/growing-and-keeping-track-of-your-super/how-to-save-more-in-your-super/government-super-contributions/low-income-super-tax-offset",c:'2026-12-13'},
 sapto:{t:"Seniors and pensioners tax offset",u:"https://www.ato.gov.au/individuals-and-families/income-deductions-offsets-and-records/tax-offsets/seniors-and-pensioners-tax-offset",c:'2026-12-13'},
 fbt:{t:"Reportable fringe benefits",u:"https://www.ato.gov.au/businesses-and-organisations/hiring-and-paying-your-workers/fringe-benefits-tax/fbt-registration-lodgment-payment-and-reporting/reportable-fringe-benefits",c:'2026-12-13'},
 fbtrate:{t:"FBT rates and thresholds",u:"https://www.ato.gov.au/tax-rates-and-codes/fringe-benefits-tax-rates-and-thresholds",c:'2026-12-13'},
 paygw:{t:"Schedule 1 \u2013 withholding formulas",u:"https://www.ato.gov.au/tax-rates-and-codes/payg-withholding-schedule-1-statement-of-formulas-for-calculating-amounts-to-be-withheld/coefficients-to-use-in-formulas-for-withholding-from-weekly-payments",c:'2026-12-13'},
 leave:{t:"Schedule 7 \u2013 unused leave on termination",u:"https://www.ato.gov.au/tax-rates-and-codes/payg-withholding-schedule-7-tax-table-for-unused-leave-payments-on-termination-of-employment",c:'2026-12-13'},
 etp:{t:"Employment termination payments: caps and limits",u:"https://www.ato.gov.au/tax-rates-and-codes/key-superannuation-rates-and-thresholds/employment-termination-payments",c:'2026-12-13'},
 etptax:{t:"How ETP components are taxed",u:"https://www.ato.gov.au/individuals-and-families/jobs-and-employment-types/working-as-an-employee/leaving-your-job/how-etp-components-are-taxed",c:'2026-12-13'},
 sbito:{t:"Small business income tax offset",u:"https://www.ato.gov.au/businesses-and-organisations/income-deductions-and-concessions/income-and-deductions-for-business/concessions-offsets-and-rebates/small-business-income-tax-offset",c:'2026-12-13'},
 frank:{t:"Franking tax offsets",u:"https://www.ato.gov.au/forms-and-instructions/you-and-your-shares-2022/franking-tax-offsets",c:'2026-12-13'},
 tests:{t:"Income tests (adjusted taxable income)",u:"https://www.ato.gov.au/individuals-and-families/income-deductions-offsets-and-records/income-tests",c:'2026-12-13'}
};
