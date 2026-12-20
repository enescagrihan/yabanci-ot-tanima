// "Yöntem ve Literatür" sayfası: docs/literatur_taramasi.md dosyasını çekip HTML'e çevirir.
// Markdown'ı sunucuda kopyalamak yerine tarayıcıda çeviriyoruz; böylece dokümanın tek
// bir kaynağı olur (repo, README ve site aynı dosyayı gösterir).
import { marked } from "/static/vendor/marked.esm.js";

const DOC_URL = "/docs/literatur_taramasi.md";

// Başlıktan URL'de kullanılabilecek bir kimlik (id) üret: "2.1 Klasik..." -> "21-klasik-..."
const slugify = (text) =>
  text.toLocaleLowerCase("tr").replace(/[^\p{L}\p{N}\s-]/gu, "").trim().replace(/\s+/g, "-");

function buildToc(article) {
  const items = [...article.querySelectorAll("h2, h3")].map((h) => {
    h.id = slugify(h.textContent);
    return `<li class="${h.tagName.toLowerCase()}"><a href="#${h.id}">${h.textContent}</a></li>`;
  });
  return `<h2>İçindekiler</h2><ol>${items.join("")}</ol>`;
}

async function render() {
  const article = document.getElementById("doc");
  try {
    const res = await fetch(DOC_URL);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    // Doküman repoda "../assets/x.svg" yolunu kullanıyor (GitHub'da doğru görünsün diye);
    // sitede bu dosyalar "/assets/x.svg" adresinden sunuluyor.
    const md = (await res.text()).replaceAll("](../assets/", "](/assets/");
    article.innerHTML = marked.parse(md);
    // Kaynakçadaki dış bağlantılar yeni sekmede açılsın.
    article.querySelectorAll('a[href^="http"]').forEach((a) => {
      a.target = "_blank";
      a.rel = "noopener";
    });
    document.getElementById("toc").innerHTML = buildToc(article);
    // Kimlikler rakamla başlayabildiği için querySelector("#4-...") geçersiz seçici olur;
    // getElementById bu kısıtlamaya takılmaz.
    if (location.hash) {
      document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
    }
  } catch (err) {
    article.textContent = `Doküman yüklenemedi: ${err.message}`;
  }
}

render();
