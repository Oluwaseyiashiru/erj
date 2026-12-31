/* Sign-in and class videos for students, instructors and admins.
   Every check happens on the server. Nothing here is a secret: the key below is Supabase's public key. */
(function () {
  'use strict';
  var URL_ = 'https://vpbozjamhxlwrdgnjdsl.supabase.co', KEY = 'sb_publishable_UVqpPwRyJHSbRT4O0lMp3w_cgt9iLoy', T = 'erj_token';
  // the old browser-only accounts kept passwords on the device: clear them
  try { localStorage.removeItem('rjm_users'); localStorage.removeItem('rjm_session'); } catch (e) {}
  function token() { try { return localStorage.getItem(T) || ''; } catch (e) { return ''; } }
  function api(fn, body) {
    return fetch(URL_ + '/rest/v1/rpc/' + fn, { method: 'POST', headers: { apikey: KEY, 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.status === 204 ? null : r.json(); });
  }
  function mine(fn, body) { return api(fn, Object.assign({ p_token: token() }, body)); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  var HOME = { student: 'dashboard.html', instructor: 'instructor.html', admin: 'admin.html' };

  // Resolves with the signed-in person, or sends the visitor to the login page. A network fault never signs anyone out.
  function guard(roles, next) {
    var login = '/login.html' + (next ? '?next=' + next : '');
    if (!token()) { location.replace(login); return new Promise(function () {}); }
    return mine('erj_me').then(function (me) {
      if (!me) { localStorage.removeItem(T); location.replace(login); return new Promise(function () {}); }
      if (roles && roles.indexOf(me.role) < 0) { location.replace('/' + HOME[me.role]); return new Promise(function () {}); }
      return me;
    });
  }
  function signIn(email, code) {
    return api('erj_sign_in', { p_email: email, p_code: code }).then(function (r) { if (r.ok) localStorage.setItem(T, r.token); return r; });
  }
  function signOut() {
    var go = function () { localStorage.removeItem(T); location.replace('/login.html'); };
    mine('erj_sign_out').then(go, go);
  }

  /* ── video: fetched in small pieces with the student's sign-in, so there is no link to copy ── */
  var TYPE = 'video/mp4; codecs="avc1.640032,mp4a.40.2"', run = 0;
  function piece(stage, day, n, tries) {
    return fetch(URL_ + '/functions/v1/erj-video', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: token(), stage: stage, day: day, piece: n }) })
      .then(function (r) {
        if (r.status === 403) throw new Error('403');
        if (!r.ok) throw new Error('net');
        return r.arrayBuffer().then(function (b) { return { buf: b, of: Number(r.headers.get('x-pieces')) }; });
      }).catch(function (e) {
        if (e.message === '403' || !tries) throw e;
        return new Promise(function (ok) { setTimeout(ok, 1500); }).then(function () { return piece(stage, day, n, tries - 1); });
      });
  }
  function once(el, ev) { return new Promise(function (ok) { el.addEventListener(ev, ok, { once: true }); }); }

  function play(box, me, stage, d) {
    var id = ++run, old = box.querySelector('video');
    if (old) { old.pause(); if (old.src) URL.revokeObjectURL(old.src); }
    box.innerHTML = '<video playsinline controls disablepictureinpicture disableremoteplayback controlslist="nodownload nofullscreen noremoteplayback"></video><span class="wm"></span><div class="say">Loading the video</div>';
    var v = box.querySelector('video'), wm = box.querySelector('.wm'), say = box.querySelector('.say');
    wm.textContent = me.email;
    v.disableRemotePlayback = true;
    var spot = 0, SPOTS = [['4%', '6%'], ['58%', '8%'], ['32%', '80%'], ['62%', '72%']];
    v.addEventListener('timeupdate', function () { var s = Math.floor(v.currentTime / 20) % 4; if (s !== spot) { spot = s; wm.style.left = SPOTS[s][0]; wm.style.top = SPOTS[s][1]; } });
    v.addEventListener('loadeddata', function () { say.hidden = true; });
    function fail(e) {
      if (id !== run) return;
      say.hidden = false;
      say.innerHTML = e && e.message === '403' ? '<span>This video is not open on your account yet.</span>' : '<span>The video stopped loading. Check your network.</span><button class="b go" type="button">Try again</button>';
      var b = say.querySelector('button'); if (b) b.onclick = function () { play(box, me, stage, d); };
    }
    var MS = window.ManagedMediaSource || window.MediaSource;
    if (!MS || !MS.isTypeSupported(TYPE)) {       // older iPhones: load it all, then play
      var parts = [];
      (function next(n) {
        return piece(stage, d.day, n, 3).then(function (p) {
          if (id !== run) return;
          parts.push(p.buf);
          say.textContent = 'Loading ' + Math.round((n + 1) / p.of * 100) + '%';
          if (n + 1 < p.of) return next(n + 1);
          v.src = URL.createObjectURL(new Blob(parts, { type: 'video/mp4' })); v.play().catch(function () { say.hidden = true; });
        });
      })(0).catch(fail);
      return;
    }
    var ms = new MS(); v.src = URL.createObjectURL(ms);
    ms.addEventListener('sourceopen', function () {
      var sb = ms.addSourceBuffer(TYPE); ms.duration = d.secs;
      (function next(n) {
        if (id !== run) return;
        var ahead = v.buffered.length ? v.buffered.end(v.buffered.length - 1) - v.currentTime : 0;
        if (ahead > 90) return Promise.race([once(v, 'timeupdate'), once(v, 'seeking')]).then(function () { return next(n); });
        return piece(stage, d.day, n, 3).then(function (p) {
          if (id !== run) return;
          sb.appendBuffer(p.buf);
          return once(sb, 'updateend').then(function () { if (n + 1 < p.of) return next(n + 1); if (ms.readyState === 'open') ms.endOfStream(); });
        });
      })(0).catch(fail);
    }, { once: true });
    v.play().catch(function () {});
  }
  function fullscreen(box) {
    var v = box.querySelector('video');
    if (document.fullscreenElement) document.exitFullscreen();
    else if (box.requestFullscreen) box.requestFullscreen(); else if (v && v.webkitEnterFullscreen) v.webkitEnterFullscreen();
  }

  /* ── instructor and admin page ── */
  function staff(root, me) {
    var admin = me.role === 'admin', of = function (k) { return me.items.filter(function (i) { return i.kind === k; }); };
    var day = function (d) { return d ? new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : ''; };
    root.innerHTML =
      '<h1>Welcome, ' + esc(me.name.split(' ')[0] || me.role) + '</h1><p>' + (admin ? 'Add or remove people in your ERJ Students sheet. This page follows it.' : 'Your class, manuals and lesson videos.') + '</p>' +
      '<div class="row"><a class="b go" href="dashboard.html">Watch the class videos</a><a class="b" href="blog-admin.html">Blog manager</a><button class="b" type="button" id="out">Sign out</button></div>' +
      '<section class="box f"><h2>Message to students</h2><label>It shows at the top of every dashboard<textarea id="nt" rows="3" maxlength="600">' + esc(me.settings.notice) + '</textarea></label>' +
      (admin ? '<label>WhatsApp class group link<input id="cl" inputmode="url" placeholder="https://chat.whatsapp.com/" value="' + esc(me.settings.class_link) + '"></label>' : '') +
      '<div class="row"><button class="b go" type="button" id="sv">Save</button></div><div class="msg" id="sm" role="status"></div></section>' +
      '<section class="box"><h2>People and progress</h2><p id="pc">Loading</p><div class="f"><input id="q" type="search" placeholder="Search by name or cohort" aria-label="Search people"></div><div class="tw"><table><thead><tr><th>Name</th>' + (admin ? '<th>Email</th><th>Role</th>' : '') + '<th>Cohort</th><th>Stage 1</th><th>Stage 2</th><th>Stage 3</th><th>Stage 4</th><th>Last seen</th>' + (admin ? '<th>Code sent</th><th>Access</th>' : '') + '</tr></thead><tbody id="tb"></tbody></table></div></section>' +
      '<section class="box"><h2>Instructor manuals</h2><div class="files">' + of('Manual').map(function (i) { return '<a target="_blank" rel="noopener" href="' + esc(i.url) + '">' + esc(i.title) + '<small>Google Doc</small></a>'; }).join('') + '</div></section>' +
      '<section class="box"><h2>Session guides</h2><p>From the earlier 10-session edition.</p>' + of('Session').map(function (i) {
        return '<details><summary>' + esc(i.title) + '</summary><p>' + esc(i.note) + '</p>' + (i.body || []).map(function (s) {
          return '<h3 style="margin-top:14px">' + esc(s.heading) + '</h3>' + (s.content ? '<p>' + esc(s.content) + '</p>' : '') + (s.tip ? '<p>' + esc(s.tip) + '</p>' : '') + (s.list ? '<ul>' + s.list.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '') +
            (s.table ? '<div class="tw"><table><tr>' + s.table.headers.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' + s.table.rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</table></div>' : '');
        }).join('') + '</details>';
      }).join('') + '</section>';
    var $ = function (i) { return document.getElementById(i); }, people = [];
    function draw() {
      var q = $('q').value.toLowerCase();
      $('tb').innerHTML = people.filter(function (p) { return (p.name + ' ' + p.cohort + ' ' + (p.email || '')).toLowerCase().indexOf(q) > -1; }).map(function (p) {
        return '<tr><td>' + esc(p.name) + '</td>' + (admin ? '<td>' + esc(p.email) + '</td><td>' + esc(p.role) + '</td>' : '') + '<td>' + esc(p.cohort) + '</td>' +
          [1, 2, 3, 4].map(function (s) { return '<td>' + (p.stages.indexOf(s) < 0 ? '' : p.done[s - 1] + ' of 5') + '</td>'; }).join('') + '<td>' + day(p.seen) + '</td>' + (admin ? '<td>' + day(p.code_at) + '</td><td>' + (p.active ? 'Open' : 'Closed') + '</td>' : '') + '</tr>';
      }).join('');
    }
    $('q').oninput = draw; $('out').onclick = signOut;
    mine('erj_staff').then(function (l) { people = l || []; var n = people.filter(function (p) { return p.role === 'student' && p.active; }).length; $('pc').textContent = n + (n === 1 ? ' student has access.' : ' students have access.'); draw(); }, function () { $('pc').textContent = 'The list did not load. Refresh the page.'; });
    $('sv').onclick = function () {
      var m = $('sm'); m.className = 'msg'; m.textContent = 'Saving';
      Promise.all([mine('erj_set', { p_name: 'notice', p_value: $('nt').value.trim() }), admin ? mine('erj_set', { p_name: 'class_link', p_value: $('cl').value.trim() }) : true]).then(function (r) {
        var bad = !r[0] || !r[1]; m.className = 'msg' + (bad ? ' bad' : ''); m.textContent = bad ? (r[0] ? 'Message saved. The group link must start with https://chat.whatsapp.com/' : 'Not saved. Sign in again.') : 'Saved';
      }, function () { m.className = 'msg bad'; m.textContent = 'Not saved. Check your network and try again.'; });
    };
  }
  window.ERJP = { guard: guard, mine: mine, esc: esc, signIn: signIn, signOut: signOut, play: play, fullscreen: fullscreen, staff: staff, token: token, HOME: HOME };
})();
