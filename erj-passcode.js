/* Loaded by The Mentorine School's ERJ activation page (thementorineschool.com/access.html?via=erj).
   It asks the server whether this email and ERJ code belong together. No codes or code rules live in this file. */
window.ERJPasscode = { validate: function (raw) {
  var code = String(raw || '').toUpperCase().replace(/\s+/g, ''), email = (document.getElementById('eEmail') || {}).value || '';
  if (!code || !email) return { ok: false, reason: 'empty' };
  try {
    // the page needs the answer at once, so this request is synchronous
    var x = new XMLHttpRequest(); x.open('POST', 'https://vpbozjamhxlwrdgnjdsl.supabase.co/rest/v1/rpc/erj_code_ok', false);
    x.setRequestHeader('apikey', 'sb_publishable_UVqpPwRyJHSbRT4O0lMp3w_cgt9iLoy'); x.setRequestHeader('Content-Type', 'application/json');
    x.send(JSON.stringify({ p_email: email, p_code: code }));
    var r = JSON.parse(x.responseText);
    if (!r.ok) return { ok: false, reason: 'invalid' };
    var n = (/\d+/.exec(r.cohort) || [])[0];
    // the free Mentorine months come with the full Foundation Training, all four stages
    return { ok: true, code: code, stages: r.stages.length === 4 ? ['stage1', 'stage2', 'stage3', 'stage4'] : [], cohort: n ? { n: n } : null, legacy: false };
  } catch (e) { return { ok: false, reason: 'invalid' }; }
} };
