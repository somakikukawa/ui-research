(function () {
  // 同じ画像を 2 回目以降に使う所は、1 回目の <img> の src を写す（HTML に同じ画像を二重に埋め込まないため）。
  document.querySelectorAll('img[data-img-ref]').forEach(function (img) {
    var first = document.querySelector('img[data-img-id="' + img.getAttribute('data-img-ref') + '"]');
    if (first) img.src = first.src;
  });

  // 要点表示: スクショ・図・記録を隠し、結論と根拠だけにする。
  var sw = document.getElementById('key-only');
  if (sw) {
    sw.addEventListener('click', function () {
      var on = !document.body.classList.contains('key-only');
      document.body.classList.toggle('key-only', on);
      sw.setAttribute('aria-checked', String(on));
    });
  }

  // 拡大表示: 画像と説明を一緒に出し、同じ並び（論点の中のスクショ全部・横並び・論点×製品マトリクス・対比の行）の中を前後に移る。
  var lb = document.getElementById('lightbox');
  if (!lb) return;
  var big = lb.querySelector('.lb-stage img');
  var cap = lb.querySelector('.lb-cap');
  var count = lb.querySelector('.lb-count');
  var prev = lb.querySelector('.lb-nav.prev');
  var next = lb.querySelector('.lb-nav.next');
  var group = [], index = 0, opener = null;

  function groupOf(btn) {
    // 型ごとにまとめたスクショは、論点の中で型をまたいで（A の最後 → B の最初）続けて移れるようにする。
    // closest() は一番近い祖先を返すので、広いまとまり（.shotgroups）を先に調べる。
    var order = ['.shotgroups', '.shots', '.strip', '.matrix', '.crow', 'figure.diagram', 'section'];
    for (var i = 0; i < order.length; i++) {
      var box = btn.closest(order[i]);
      if (box) return Array.prototype.slice.call(box.querySelectorAll('button.zoom'));
    }
    return [btn];
  }

  // 説明: スクショはその figcaption を、マトリクスの画像は行・列の見出しと添え書きを使う。
  function captionOf(btn) {
    var frag = document.createElement('div');
    var fig = btn.closest('figure');
    if (fig && fig.querySelector('figcaption')) {
      frag.innerHTML = fig.querySelector('figcaption').innerHTML;
      return frag;
    }
    var parts = [];
    var cell = btn.closest('td');
    if (cell) {
      var row = cell.parentElement.querySelector('th');
      var table = cell.closest('table');
      var col = table && table.querySelectorAll('thead th')[Array.prototype.indexOf.call(cell.parentElement.children, cell)];
      var where = [row && row.textContent.trim(), col && col.textContent.trim()].filter(Boolean).join(' · ');
      if (where) parts.push('<span class="prod">' + where + '</span>');
    }
    var ccol = btn.closest('.ccol');
    if (ccol) {
      var h = btn.closest('.crow').querySelector('h3');
      parts.push('<span class="prod">' + (h ? h.textContent + ' · ' : '') + ccol.querySelector('.head').textContent + '</span>');
      var p = ccol.querySelector('p');
      if (p) parts.push(p.innerHTML);
    }
    var thumb = btn.closest('.thumb');
    if (thumb) {
      var l = thumb.querySelector('.lbl'), n = thumb.querySelector('.note');
      if (l) parts.push('<b>' + l.innerHTML + '</b>');
      if (n) parts.push(n.innerHTML);
    }
    if (!parts.length) parts.push(btn.querySelector('img').alt);
    frag.innerHTML = parts.join('<br>');
    return frag;
  }

  function show(i) {
    index = (i + group.length) % group.length;
    var btn = group[index], img = btn.querySelector('img');
    big.src = img.currentSrc || img.src;
    big.alt = img.alt;
    cap.replaceChildren(captionOf(btn));
    var many = group.length > 1;
    count.textContent = many ? (index + 1) + ' / ' + group.length : '';
    prev.hidden = next.hidden = !many;
  }

  function open(btn) {
    opener = btn;
    group = groupOf(btn);
    show(group.indexOf(btn));
    lb.hidden = false;
    document.body.style.overflow = 'hidden';
    lb.focus();
  }

  function close() {
    lb.hidden = true;
    big.removeAttribute('src');
    document.body.style.overflow = '';
    if (opener) opener.focus();
  }

  document.querySelectorAll('button.zoom').forEach(function (b) {
    b.addEventListener('click', function () { open(b); });
  });
  prev.addEventListener('click', function (e) { e.stopPropagation(); show(index - 1); });
  next.addEventListener('click', function (e) { e.stopPropagation(); show(index + 1); });
  // 暗い地の部分を押したら閉じる（画像・説明・ボタンの上では閉じない）。
  lb.addEventListener('click', function (e) { if (e.target === lb || e.target.classList.contains('lb-stage')) close(); });
  // 説明の中の出典の番号を押したら、閉じてから出典へ移る。
  cap.addEventListener('click', function (e) { if (e.target.closest('a[href^="#"]')) close(); });
  document.addEventListener('keydown', function (e) {
    if (lb.hidden) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft' && group.length > 1) { e.preventDefault(); show(index - 1); }
    else if (e.key === 'ArrowRight' && group.length > 1) { e.preventDefault(); show(index + 1); }
  });
})();
