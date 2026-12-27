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
  if ("boBac" in b.dataset) b.closest(".hangbac").remove();
  if ("menu" in b.dataset) b.setAttribute("aria-expanded", document.body.classList.toggle("mo-menu"));
});
document.addEventListener("submit", e => {
  const f = e.target;
  if (f.dataset.hoi && !confirm(f.dataset.hoi)) return e.preventDefault();
  if (f.method === "post") { if (f.dataset.da) return e.preventDefault(); f.dataset.da = 1; }   // tránh bấm hai lần
});
addEventListener("pageshow", () => $$("form[data-da]").forEach(f => delete f.dataset.da));
