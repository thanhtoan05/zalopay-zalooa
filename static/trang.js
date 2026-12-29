// Tiện ích nhỏ. Mọi kiểm tra quan trọng đều làm ở máy chủ, tắt JavaScript vẫn dùng được các chức năng chính.
const $$ = (s, g = document) => [...g.querySelectorAll(s)];
const cham = v => v.replace(/\D/g, "").replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+$)/g, ".");

document.addEventListener("input", e => { if (e.target.matches("[data-tien]")) e.target.value = cham(e.target.value); });
document.addEventListener("change", e => {
  if (e.target.matches("[data-gui]")) e.target.form.requestSubmit();
  if (e.target.matches("[data-xem-anh]") && e.target.files[0]) {
    const a = document.getElementById(e.target.dataset.xemAnh), i = new Image();
    i.src = URL.createObjectURL(e.target.files[0]); i.alt = ""; i.className = "anh"; a.replaceChildren(i);
  }
});
document.addEventListener("click", async e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.cong) {
    const o = b.parentElement.querySelector("input");
    o.value = Math.min(+o.dataset.toiDa, Math.max(1, (parseInt(o.value) || 1) + +b.dataset.cong));
  }
  if (b.dataset.chep) {
    const o = document.getElementById(b.dataset.chep), cu = b.textContent;
    try { await navigator.clipboard.writeText(o.textContent); b.textContent = "Đã sao chép"; }
    catch { getSelection().selectAllChildren(o); b.textContent = "Đã chọn, nhấn giữ để sao chép"; }
    setTimeout(() => b.textContent = cu, 1800);
  }
  if ("themBac" in b.dataset) {
    const g = b.closest("form").querySelector(".bacs"), m = g.lastElementChild.cloneNode(true);
    $$("input", m).forEach(i => { i.value = ""; i.readOnly = false; });
    $$("button", m).forEach(x => x.hidden = false);
    if (g.children.length < 10) { g.append(m); m.querySelector("input").focus(); }
  }
  if ("boBac" in b.dataset) { const f = b.form; b.closest(".hangbac").remove(); f?.dispatchEvent(new Event("input", { bubbles: true })); }
  if ("menu" in b.dataset) b.setAttribute("aria-expanded", document.body.classList.toggle("mo-menu"));
});
document.addEventListener("submit", e => {
  const f = e.target;
  if (f.dataset.hoi && !confirm(f.dataset.hoi)) return e.preventDefault();
  if (f.method === "post") { if (f.dataset.da) return e.preventDefault(); f.dataset.da = 1; }   // tránh bấm hai lần
  const c = f.querySelector("[data-cho]"); if (c) { c.dataset.cu = c.textContent; c.textContent = c.dataset.cho; c.setAttribute("aria-busy", "true"); }
});
addEventListener("pageshow", () => {
  $$("form[data-da]").forEach(f => delete f.dataset.da);
  $$("[data-cu]").forEach(c => { c.textContent = c.dataset.cu; c.removeAttribute("aria-busy"); delete c.dataset.cu; });
});

// Số tiền lớn tự thu nhỏ khi không vừa chiều ngang, không bao giờ xuống dòng
const vua = (khung, rong) => { for (const c of [56, 48, 40, 32, 26]) { khung.style.fontSize = c + "px"; if (rong() <= khung.parentElement.clientWidth - 32) break; } };
$$("[data-co-tien]").forEach(k => { const lam = () => vua(k, () => k.scrollWidth); lam(); document.fonts?.ready.then(lam); addEventListener("resize", lam); });

// Nhập số tiền bằng bàn phím số trên màn hình hoặc bàn phím thật. Giá trị giữ dạng chuỗi chữ số, không tính số thực.
const nhap = document.querySelector("[data-nhap-tien]");
if (nhap) {
  const o = nhap.elements.hoan, ghi = nhap.elements.loi_nhan, loi = nhap.querySelector(".loinhap"), toiDa = nhap.dataset.toiDa;
  const lon = (a, b) => a.length !== b.length ? a.length > b.length : a > b;
  const do_ = o.parentElement.appendChild(document.createElement("span"));   // bản sao ẩn để đo bề rộng thật của số
  do_.className = "dotien"; do_.setAttribute("aria-hidden", "true");
  let so = "0";
  const cuoi = () => { if (document.activeElement === o) o.setSelectionRange(o.value.length, o.value.length); };   // con trỏ luôn ở cuối số
  const ve = () => {
    o.value = cham(so);
    vua(o.parentElement, () => {
      do_.textContent = o.value; const r = Math.ceil(do_.getBoundingClientRect().width) + 1; o.style.width = r + "px"; return r + 30;
    });
    cuoi();
  };
  const dat = moi => {
    moi = moi.replace(/\D/g, "").replace(/^0+(?=\d)/, "") || "0";
    const qua = lon(moi, toiDa);
    loi.textContent = qua ? `Chỉ hoàn được tối đa ${cham(toiDa)}đ` : "";
    if (!qua) so = moi;
    ve();
  };
  nhap.querySelector(".phim").hidden = false;
  nhap.classList.add("co-phim"); ["click", "focus", "keyup"].forEach(s => o.addEventListener(s, cuoi));
  o.inputMode = "none";                                 // đã có bàn phím riêng nên không mở bàn phím của máy
  o.addEventListener("input", () => dat(o.value));
  o.addEventListener("keydown", e => {                  // xóa đúng một chữ số, kể cả khi con trỏ đứng cạnh dấu chấm
    if (e.key === "Backspace" && o.selectionStart === o.selectionEnd) { e.preventDefault(); dat(so.slice(0, -1)); }
  });
  nhap.addEventListener("mousedown", e => { if (e.target.closest("[data-phim],[data-dat]")) e.preventDefault(); });
  nhap.addEventListener("click", e => {
    const b = e.target.closest("[data-phim],[data-dat]"); if (!b) return;
    if (b.dataset.dat) return dat(b.dataset.dat);
    dat(b.dataset.phim === "xoa" ? so.slice(0, -1) : so + b.dataset.phim);
  });
  ghi.addEventListener("focus", () => document.body.classList.add("dang-ghi-chu"));
  ghi.addEventListener("blur", () => setTimeout(() => document.body.classList.remove("dang-ghi-chu"), 120));
  ghi.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); o.focus(); } });
  nhap.addEventListener("submit", e => { if (so === "0") { e.preventDefault(); loi.textContent = "Nhập số tiền cần hoàn"; o.focus(); } });
  dat(o.value); document.fonts?.ready.then(ve); addEventListener("resize", ve);
}

// Khung chat: cuộn xuống tin mới nhất, tự lấy tin mới khi trang đang mở (dừng sau 10 phút không dùng)
const tin = document.querySelector("[data-lam-moi]");
if (tin) {
  const khung = tin.parentElement, xuong = () => khung.scrollTop = khung.scrollHeight;
  let luc = Date.now();
  if (tin.children.length > 1) xuong();
  ["pointerdown", "keydown"].forEach(e => addEventListener(e, () => luc = Date.now()));
  setInterval(async () => {
    if (document.hidden || Date.now() - luc > 6e5) return;
    try {
      const r = await fetch(location.href); if (!r.ok || r.redirected) return;
      const moi = new DOMParser().parseFromString(await r.text(), "text/html").getElementById("tin");
      if (moi && moi.innerHTML !== tin.innerHTML) { tin.innerHTML = moi.innerHTML; xuong(); }
    } catch { /* mất mạng tạm thời, thử lại lần sau */ }
  }, 6000);
}

// Cách tính hoa hồng: chỉ gửi các ô của cách đang chọn
$$("select[name=cach]").forEach(c => {
  const xem = () => $$("[data-cach]", c.form).forEach(x => x.disabled = x.dataset.cach !== c.value);
  c.addEventListener("input", xem); addEventListener("pageshow", xem); xem();
});

// Ô tính hoa hồng: gõ tới đâu hỏi máy chủ tới đó, công thức chỉ nằm ở máy chủ
$$("form[data-tinh]").forEach(f => {
  const o = f.querySelector(".ketqua"); let hen, lan = 0;
  f.addEventListener("input", () => {
    clearTimeout(hen);
    hen = setTimeout(async () => {
      const p = new URLSearchParams([...new FormData(f)].filter(([k]) => ["doanh_thu", "moc", "ty_le", "ct", "cach", "tien_don"].includes(k))), nay = ++lan;
      try {
        const r = await fetch(`${f.dataset.tinh}?${p}`); if (!r.ok || r.redirected) return;
        const t = await r.text(); if (nay === lan) o.innerHTML = t;
      } catch { /* mất mạng tạm thời, gõ tiếp sẽ tính lại */ }
    }, 250);
  });
});
// Nút chỉ bật khi đã tích đủ các ô đồng ý
$$("form[data-dong-y]").forEach(f => {
  const n = f.querySelector(".nut.chinh"), xem = () => n.disabled = $$("input[type=checkbox]", f).some(x => !x.checked);
  f.addEventListener("change", xem); addEventListener("pageshow", xem); xem();
});
