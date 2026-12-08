"""Build the Shopify version of the ring studio from index.html.

  python3 tools/build_shopify.py OUT_DIR [PRICES_JSON]

Writes a theme-shaped folder into OUT_DIR:
  theme/sections/pkh-ring-studio.liquid     the studio as one theme section (styles isolated in a shadow root)
  theme/templates/product.ring-studio.json  a product template that holds only that section
  theme/assets/pkh-ring-*.png|jpg           every image, renamed flat (theme assets cannot sit in folders)
With PRICES_JSON (kept outside this public repo) it also writes:
  product-import.csv                        the draft product: one variant at each price a ring can come to, for Shopify's product import
  ../shop-preview.html next to index.html   a local test page with a stand-in store header and cart

index.html stays the single source: edit it, then run this again.
"""
import csv, json, re, shutil, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1]); prices = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
html = (REPO / 'index.html').read_text()

css = re.search(r'<style>\n(.*?)</style>', html, re.S).group(1)
main = re.search(r'<main class="studio">.*?</main>', html, re.S).group(0)
gallery = re.search(r'<section class="gallery" id="gallery" hidden>.*?</section>\n', html, re.S).group(0)
modal = re.search(r'<div class="modal-bg" id="modalBg">.*?\n</div>\n', html, re.S).group(0)
js = re.search(r'<script>\n(.*?)</script>', html, re.S).group(1)
fonts = '\n'.join(re.findall(r'<link [^>]*fonts\.g[^>]*>', html))

def swap(text, a, b):
    assert text.count(a) == 1, a
    return text.replace(a, b)
# the studio's styles live in a shadow root: the store's theme cannot reach in, and these cannot leak out
css = swap(css, ':root{', ':host{')
css = swap(css, 'html,body{margin:0;padding:0}\n', '')
css = swap(css, 'body{background:var(--paper);', ':host{all:initial; display:block; background:var(--paper);')
css = swap(css, '.modal-bg{position:fixed; inset:0;', '.modal-bg{position:fixed; inset:0; z-index:2147483000;')
css = swap(css, '.studio{display:grid; grid-template-columns:minmax(0,1.3fr) minmax(380px,1fr); min-height:calc(100vh - 70px)}',
                '.studio{display:grid; grid-template-columns:minmax(0,1.3fr) minmax(380px,1fr); max-width:1500px; margin:0 auto}')
js = swap(js, 'const ROOT = document;', 'const ROOT = __root;')
js = swap(js, 'const SHOP = null;', 'const SHOP = __shop;')
for part in (css, main, gallery, modal, js):
    assert '{%' not in part and '{{' not in part and '</script' not in part and '</template' not in part

# ---- images, flat names
files = []
adir = out / 'theme' / 'assets'; adir.mkdir(parents=True, exist_ok=True)
for kind, pattern in (('stones', '*.png'), ('bottom', '*.png'), ('rings', '*.*')):
    for metal in ('gold', 'rose', 'silver'):
        for f in sorted((REPO / 'img' / kind / metal).glob(pattern)):
            files.append((f, f'{kind}-{metal}-{f.name}'))
files.append((REPO / 'img/bottom/shadow.png', 'bottom-shadow.png'))
for src, name in files: shutil.copyfile(src, adir / ('pkh-ring-' + name))
names = [n for _, n in files]

BOOT = """(function(){
  var id = %(id)s;
  var host = document.getElementById('pkh-ring-' + id);
  if (!host || host.shadowRoot) return;
  var __shop = JSON.parse(document.getElementById('pkh-ring-data-' + id).textContent);
  var __root = host.attachShadow({mode:'open'});
  __root.appendChild(document.getElementById('pkh-ring-tpl-' + id).content.cloneNode(true));
  if (__shop.heading) __root.querySelector('h1').textContent = __shop.heading;
  if (__shop.lede) __root.querySelector('.lede').textContent = __shop.lede;
%(raw0)s
%(js)s
%(raw1)s
})();"""
def page(id_expr, id_text, top, data, raw0, raw1):
    return f"""{fonts}
<div class="pkh-ring-studio" id="pkh-ring-{id_text}" style="--top:{top}px"></div>
<script type="application/json" id="pkh-ring-data-{id_text}">{data}</script>
<template id="pkh-ring-tpl-{id_text}">{raw0}
<style>
{css}</style>
{main}
{gallery}{modal}{raw1}</template>
<script>
{BOOT % dict(id=id_expr, js=js, raw0=raw0, raw1=raw1)}
</script>
"""

liquid_data = """{
  "cartAddUrl": {{ routes.cart_add_url | append: '.js' | json }},
  "cartUrl": {{ routes.cart_url | json }},
  "currency": {{ cart.currency.iso_code | json }},
  "heading": {{ section.settings.heading | json }},
  "lede": {{ section.settings.lede | json }},
  "naturalGrade": {{ section.settings.natural_grade | json }},
  "prices": {"base": {"N030": {{ section.settings.price_n030 | json }}, "N070": {{ section.settings.price_n070 | json }}, "N100": {{ section.settings.price_n100 | json }}, "L030": {{ section.settings.price_l030 | json }}, "L070": {{ section.settings.price_l070 | json }}, "L100": {{ section.settings.price_l100 | json }}},
             "upsize": {{ section.settings.upsize | default: 0 | json }}, "plain": {{ section.settings.plain_off | default: 0 | json }}, "twin": {{ section.settings.twin_add | default: 0 | json }}},
  "galleryHeading": {{ section.settings.gallery_heading | json }},
  "gallery": [ {%- if pkh_product.tags contains 'ring-studio' -%}{%- for img in pkh_product.images offset: pkh_skip -%}{"src": {{ img | image_url: width: 1400 | json }}, "w": {{ img.width | json }}, "h": {{ img.height | json }}, "alt": {{ img.alt | default: pkh_product.title | json }}}{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%}{%- endif -%} ],
  "levels": { {%- if pkh_product.tags contains 'ring-studio' -%}{%- for v in pkh_product.variants -%}"{{ v.price }}":{{ v.id }}{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%}{%- endif -%} },
  "assets": { {%- for f in pkh_files -%}{{ f | json }}:{{ 'pkh-ring-' | append: f | asset_url | json }}{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%} }
}"""
CARAT_LABELS = [('030', '0.30 ct'), ('070', '0.70 ct'), ('100', '1.00 ct')]
def price_settings():
    rows = [{"type": "header", "content": "Prices"},
            {"type": "paragraph", "content": "Each line is the price for 1, 2, 3, 4 and 5 wraps at ring sizes 4 to 7, with one stone on every wrap. The bag needs the ring product to have a variant at the price a ring comes to: a ring with no such variant is requested by email instead."}]
    for key, label in (('natural', 'Natural'), ('lab', 'Lab-grown')):
        for cid, clabel in CARAT_LABELS:
            row = {"type": "text", "id": f"price_{key[0]}{cid}", "label": f"{label} {clabel}"}
            if prices: row["default"] = ', '.join(str(n) for n in prices[key][cid])
            rows.append(row)
    for sid, label, key in (('upsize', 'Sizes 7.5 to 10 add', 'upsize'), ('plain_off', 'A plain wrap (no stone) takes off', 'plain'), ('twin_add', 'A second stone on a wrap adds', 'twin')):
        rows.append({"type": "number", "id": sid, "label": label, "default": prices[key] if prices else 0})
    return rows
schema = {
  "name": "Birthstone Ring Studio", "tag": "section", "class": "pkh-ring-studio-section",
  "settings": [
    {"type": "product", "id": "product", "label": "Ring product", "info": "The product whose variants are the price levels the bag charges. It must carry the tag ring-studio: any other product shows prices but sends a request instead of filling the bag. Leave empty on a product template: the page's own product is used."},
    {"type": "text", "id": "heading", "label": "Heading", "default": "Birthstone Ring"},
    {"type": "text", "id": "lede", "label": "Line under the heading", "default": "Made to order in 14K gold with natural gemstones and your choice of natural or lab diamonds."},
    {"type": "text", "id": "natural_grade", "label": "Natural diamond quality", "info": "Shown beside the natural diamond and added to the order.", "default": "F-G color, SI1 clarity"},
    {"type": "range", "id": "sticky_top", "label": "Space for a sticky header", "min": 0, "max": 200, "step": 4, "default": 0, "unit": "px"}
  ] + price_settings() + [
    {"type": "header", "content": "Photos"},
    {"type": "paragraph", "content": "The ring product's pictures show under the builder as a row to swipe through. The first picture is the one the bag and checkout show."},
    {"type": "text", "id": "gallery_heading", "label": "Heading over the photos", "default": "Birthstone ring gallery"},
    {"type": "checkbox", "id": "gallery_first", "label": "Show the first picture in the row too", "default": False}
  ],
  "presets": [{"name": "Birthstone Ring Studio"}]
}
section = ("{%- comment -%}\n  PK HART - Birthstone Ring Studio. Built by tools/build_shopify.py from the studio's index.html:\n"
  "  change it there and rebuild, not here. The price table is this section's settings (theme editor, Prices).\n"
  "  The studio works a ring's price out from it and puts in the bag the ring product's variant at that exact price.\n{%- endcomment -%}\n"
  "{%- assign pkh_product = section.settings.product | default: product -%}\n"
  "{%- if section.settings.gallery_first -%}{%- assign pkh_skip = 0 -%}{%- else -%}{%- assign pkh_skip = 1 -%}{%- endif -%}\n"
  "{%- assign pkh_files = \"" + ','.join(names) + "\" | split: ',' -%}\n"
  + page('{{ section.id | json }}', '{{ section.id }}', '{{ section.settings.sticky_top }}', liquid_data, '{% raw %}', '{% endraw %}')
  + "{% schema %}\n" + json.dumps(schema, indent=2) + "\n{% endschema %}\n")
(out / 'theme/sections').mkdir(parents=True, exist_ok=True); (out / 'theme/templates').mkdir(parents=True, exist_ok=True)
(out / 'theme/sections/pkh-ring-studio.liquid').write_text(section)
(out / 'theme/templates/product.ring-studio.json').write_text(json.dumps({"sections": {"main": {"type": "pkh-ring-studio", "settings": {}}}, "order": ["main"]}, indent=2) + '\n')
print('section', len(section.encode()), 'bytes;', len(names), 'images')

# ---- the bag: a second small section that draws each studio ring in the bag as it was designed.
# The store's bag shows a product's one picture; a studio ring's bag line carries its own code (_Ring picture),
# so this section redraws that line's picture from the code, with the studio's own tables and images.
def const(name):
    m = re.search(r'^const ' + name + r' = [\[{]\n.*?^[\]}];$', js, re.S | re.M) or re.search(r'^const ' + name + r'\b.*$', js, re.M)
    assert m, name
    return m.group(0)
tables = '\n'.join(const(n) for n in ('STONE_BANK', 'CUTS', 'BOTTOM_BANK', 'METALS', 'STONE_R', 'RINGS', 'PHOTO',
                                        'stoneSrc', 'seatSrc', 'ringSrc', 'bottomSrc', 'sideKey', 'lies', 'cutOf'))
for rule in ('.gem{\n  position:absolute; transform:translate(-50%,-50%); aspect-ratio:1/1;',          # the bag draws with these same rules:
             '.gem img{position:absolute; inset:0; width:100%; height:100%;',                           # if one changes in index.html, change CART_CSS to match
             '.bgem{position:absolute; transform:translate(-50%,-50%);',
             '.bgem .bshadow{left:-10%; width:120%; top:42%; height:78%}',
             '.bgem .stone-img{left:50%; top:50%; height:auto}'):
    assert rule in css, rule
CART_CSS = (':host{display:block; position:relative; aspect-ratio:1/1; flex:none}'
            '.ring-img{position:absolute; inset:0; width:100%; height:100%; object-fit:contain}'
            '.gem{position:absolute; transform:translate(-50%,-50%); aspect-ratio:1/1}'
            '.gem img{position:absolute; inset:0; width:100%; height:100%}'
            '.gem .seat{z-index:0}.gem .stone-img{z-index:1}'
            '.bgem{position:absolute; transform:translate(-50%,-50%)}'
            '.bgem img{position:absolute}'
            '.bgem .bshadow{left:-10%; width:120%; top:42%; height:78%}'
            '.bgem .stone-img{left:50%; top:50%; height:auto}')
CART_JS = r"""(function(){
  var dataEl = document.getElementById('pkh-ring-cart-data-' + %(id)s);
  if (!dataEl) return;
  var D = JSON.parse(dataEl.textContent);
%(raw0)s
const asset = path => D.assets[path.split('?')[0].replace(/^img\//, '').replace(/\//g, '-')];
""" + tables + r"""
/* A bag line's code, checked piece by piece: anything that is not a ring the studio can make is left alone. */
function read(link){
  let u; try { u = new URL(link, location.origin); } catch (e) { return null; }
  if (u.origin !== location.origin) return null;
  const c = u.searchParams.get('ring') || '';
  const m = /^([a-z])-([1-5])-([0-9a-z]{5})-([01]{5})-([01])-([a-z]+)-(\d{3})-([01]{3})-([0-9.]{0,4})$/.exec(c);
  if (!m || !METALS[m[1]] || !cutOf(m[6]) || !BOTTOM_BANK[m[6] + '-' + m[7]]) return null;
  const picks = [...m[3]].map(ch => ch === 'x' ? null : parseInt(ch, 36));
  if (!picks.every(p => p === null || (p >= 0 && p < STONE_BANK.length))) return null;
  return {metal: m[1], count: +m[2], picks, twins: [...m[4]].map(ch => ch === '1'),
          bottom: {on: m[5] === '1', cut: m[6], size: m[7], side: m[8][0] === '1', heartSide: m[8][1] === '1'},
          href: u.pathname + '?ring=' + c};
}
/* The ring as the studio draws it: the band's photo, a stone (or twins) on each wrap, the bottom stone on the loose end of the wire. */
function draw(s){
  const host = document.createElement('span'), root = host.attachShadow({mode:'open'}), imgs = [];
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.appendChild(n); return n; };
  const pic = (cls, parent, src) => { const im = add('img', cls, parent); im.alt = ''; imgs.push([im, src]); return im; };
  add('style', '', root).textContent = %(css)s;
  const R = RINGS[s.count];
  pic('ring-img', root, ringSrc(s.count, s.metal));
  for (let i = 0; i < s.count; i++){
    const p = s.picks[i], P = R.stones[i];
    if (p == null) continue;
    (s.twins[i] ? [[P[0], P[1]], [P[2], P[3]]] : [[P[0], P[1]]]).forEach(at => {
      const g = add('span', 'gem', root);
      g.style.left = (at[0] / PHOTO * 100) + '%%'; g.style.top = (at[1] / PHOTO * 100) + '%%'; g.style.width = (STONE_R * 3 / PHOTO * 100) + '%%';
      pic('seat', g, seatSrc(s.metal)); pic('stone-img', g, stoneSrc(p, s.metal));
    });
  }
  const b = s.bottom;
  if (b.on){
    const B = BOTTOM_BANK[b.cut + '-' + b.size], side = lies(b), F = R.bottom;
    const vw = side ? B.h : B.w, vh = side ? B.w : B.h;
    const bodyW = (side ? B.bh : B.bw) * F, bodyH = (side ? B.bw : B.bh) * F;
    const cx = R.seat[0] - bodyW / 2;
    const cy = Math.min(Math.max(R.seat[1] + R.drop * bodyH, R.top + bodyH / 2), PHOTO - 14 - vh * F / 2);
    const g = add('span', 'bgem', root);
    g.style.left = (cx / PHOTO * 100) + '%%'; g.style.top = (cy / PHOTO * 100) + '%%'; g.style.width = (vw * F / PHOTO * 100) + '%%'; g.style.aspectRatio = vw + ' / ' + vh;
    pic('bshadow', g, asset('img/bottom/shadow.png'));
    const im = pic('stone-img', g, bottomSrc(b.cut, b.size, s.metal));
    im.style.width = (B.w / vw * 100) + '%%';
    im.style.transform = 'translate(-50%%,-50%%)' + (side ? ' rotate(' + (cutOf(b.cut).spin || -90) + 'deg)' : '');
  }
  const ready = Promise.all(imgs.map(([im, src]) => new Promise((ok, no) => { if (!src) return no(); im.onload = ok; im.onerror = no; im.src = src; })));
  return {host, ready};
}
const rows = document.querySelectorAll(D.row);
if (rows.length !== D.count) return;                 // the bag is not laid out as expected: leave it as it is
D.rings.forEach(r => {
  const s = read(r.link), row = rows[r.line - 1], holder = row && row.querySelector(D.picture);
  if (!s || !holder) return;
  const old = holder.querySelector('img'), ring = draw(s);
  ring.ready.then(() => {                            // the product's picture stays until the whole ring is ready to show
    let share = 1;
    if (old){ const a = old.getBoundingClientRect(), h = holder.getBoundingClientRect(); if (h.width > 0 && a.width > 0) share = Math.min(a.width, a.height) / h.width; }
    ring.host.style.width = (share * 100) + '%%';
    holder.replaceChildren(ring.host);
    const was = holder.getAttribute('href');         // the line's links open this ring, not the last one designed
    if (was) row.querySelectorAll('a[href]').forEach(a => { if (a.getAttribute('href') === was) a.setAttribute('href', s.href); });
  }).catch(() => {});
});
%(raw1)s
})();"""
def cart_page(id_expr, data, raw0, raw1):
    return ('<script type="application/json" id="pkh-ring-cart-data-' + id_expr[1] + '">' + data + '</script>\n<script>\n'
            + CART_JS % dict(id=id_expr[0], css=json.dumps(CART_CSS), raw0=raw0, raw1=raw1) + '\n</script>\n')
cart_data = """{
  "row": {{ section.settings.row | json }},
  "picture": {{ section.settings.picture | json }},
  "count": {{ cart.items.size }},
  "rings": [ {{ pkh_rings }} ],
  "assets": { {%- for f in pkh_files -%}{{ f | json }}:{{ 'pkh-ring-' | append: f | asset_url | json }}{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%} }
}"""
cart_schema = {
  "name": "Ring Studio bag pictures", "class": "pkh-ring-cart-section",
  "settings": [
    {"type": "paragraph", "content": "Shows nothing of its own. In the bag, a ring from the Birthstone Ring Studio gets the picture of the ring as it was designed, in place of the product's one picture."},
    {"type": "text", "id": "row", "label": "One bag line (CSS selector)", "default": ".pk-cart-line"},
    {"type": "text", "id": "picture", "label": "The picture's holder inside a line (CSS selector)", "default": ".pk-cart-img"}
  ]
}
cart_section = ("{%- comment -%}\n  PK HART - Birthstone Ring Studio, in the bag. Built by tools/build_shopify.py from the studio's index.html: change it there and rebuild.\n"
  "  A studio ring's bag line holds its design code (the _Ring picture detail). This redraws that line's picture as the ring that was designed.\n"
  "  It prints nothing unless the bag holds such a ring, and leaves a line alone if anything about it is unexpected.\n{%- endcomment -%}\n"
  "{%- capture pkh_rings -%}{%- for item in cart.items -%}{%- if item.product.tags contains 'ring-studio' -%}{%- for property in item.properties -%}"
  "{%- if property.first == '_Ring picture' and property.last != blank -%}{\"line\": {{ forloop.parentloop.index }}, \"link\": {{ property.last | json }}},{%- endif -%}"
  "{%- endfor -%}{%- endif -%}{%- endfor -%}{%- endcapture -%}\n"
  "{%- assign pkh_rings = pkh_rings | strip -%}\n"
  "{%- if pkh_rings != blank -%}\n"
  "{%- assign pkh_last = pkh_rings | size | minus: 1 -%}{%- assign pkh_rings = pkh_rings | slice: 0, pkh_last -%}\n"
  "{%- assign pkh_files = \"" + ','.join(names) + "\" | split: ',' -%}\n"
  + cart_page(('{{ section.id | json }}', '{{ section.id }}'), cart_data, '{% raw %}', '{% endraw %}')
  + "{%- endif -%}\n"
  + "{% schema %}\n" + json.dumps(cart_schema, indent=2) + "\n{% endschema %}\n")
assert '{%' not in CART_JS and '{{' not in CART_JS and '{%' not in tables and '{{' not in tables
(out / 'theme/sections/pkh-ring-cart.liquid').write_text(cart_section)
# a local test page for the bag pictures (not committed): serve the repo folder and open cart-preview.html?ring=<code>&ring=<code>
local_assets = {n: 'img/' + n.replace('-', '/', 2) if n != 'bottom-shadow.png' else 'img/bottom/shadow.png' for n in names}
(REPO / 'cart-preview.html').write_text("""<!doctype html><html lang="en"><meta charset="utf-8"><title>Bag preview (local test only)</title>
<style>body{margin:0;background:#F7F5F1;font-family:serif} .pk-cart-line{display:grid;grid-template-columns:120px minmax(0,1fr) auto;gap:24px;padding:28px}
.pk-cart-img{display:flex;align-items:center;justify-content:center;aspect-ratio:4 / 5;background:#FFFFFF} .pk-cart-img img{width:88%;height:88%;object-fit:contain}
.big .pk-cart-line{grid-template-columns:900px} .big .pk-cart-img{aspect-ratio:1/1} .big .pk-cart-img img{width:100%;height:100%}</style>
<div id="lines"></div>
<script>
const q = new URLSearchParams(location.search), codes = q.getAll('ring'); if (q.get('big')) document.body.className = 'big';
document.getElementById('lines').innerHTML = codes.map(c => '<div class="pk-cart-line"><a class="pk-cart-img" href="/products/x?variant=1"><img src="img/studio/product-5-wrap.jpg" alt=""></a><a class="pk-cart-name" href="/products/x?variant=1">' + c + '</a></div>').join('');
const data = {row:'.pk-cart-line', picture:'.pk-cart-img', count: codes.length, rings: codes.map((c, i) => ({line: i + 1, link: location.origin + '/products/x?ring=' + c})), assets: """ + json.dumps(local_assets) + """};
const s = document.createElement('script'); s.type = 'application/json'; s.id = 'pkh-ring-cart-data-test'; s.textContent = JSON.stringify(data); document.body.appendChild(s);
</script>
""" + '<script>\n' + CART_JS % dict(id='"test"', css=json.dumps(CART_CSS), raw0='', raw1='') + '\n</script></html>\n')

if prices:
    # every price a ring can come to must have a variant; the list runs a little wider than that, in the same steps
    reach = set()
    for key in ('natural', 'lab'):
        for cid, _ in CARAT_LABELS:
            for w in range(1, 6):
                for big in (0, prices['upsize']):
                    for plain in range(w + 1):
                        for twin in range(w + 1 - plain):
                            reach.add(prices[key][cid][w - 1] + big - plain * prices['plain'] + twin * prices['twin'])
    step, lo, hi = prices['level_step'], prices['level_from'], prices['level_to']
    levels = list(range(lo, hi + 1, step))
    missing = sorted(reach - set(levels))
    assert not missing, f'no price level for {missing}'
    assert len(levels) <= 100, len(levels)
    variants = {str(n * 100): 40000000000 + i for i, n in enumerate(levels)}
    head = ['Handle', 'Title', 'Body (HTML)', 'Vendor', 'Type', 'Tags', 'Published', 'Option1 Name', 'Option1 Value',
            'Variant SKU', 'Variant Inventory Policy', 'Variant Fulfillment Service', 'Variant Price',
            'Variant Requires Shipping', 'Variant Taxable', 'Status']
    body = ('<p>A wrap ring made to order in 14k gold: a birthstone for each wrap, and a diamond to finish.</p>'
            '<p>Natural diamonds are F-G color, SI1 clarity. Lab-grown diamonds are available.</p>')
    with open(out / 'product-import.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(head)
        for i, n in enumerate(levels):
            first = i == 0
            w.writerow(['birthstone-wrap-ring', 'Birthstone Wrap Ring' if first else '', body if first else '', 'PK Hart' if first else '', 'Ring' if first else '',
                        'ring-studio' if first else '', 'FALSE' if first else '', 'Price' if first else '', f'${n:,}',
                        '', 'continue', 'manual', f'{n:.2f}', 'TRUE', 'TRUE', 'draft' if first else ''])
    mock = {'cartAddUrl': '/cart/add.js', 'cartUrl': '#bag', 'currency': 'USD', 'heading': 'Birthstone Ring',
            'lede': 'Made to order in 14K gold with natural gemstones and your choice of natural or lab diamonds.', 'naturalGrade': 'F-G color, SI1 clarity',
            'prices': {'base': {k[0].upper() + c: prices[k][c] for k in ('natural', 'lab') for c, _ in CARAT_LABELS},
                       'upsize': prices['upsize'], 'plain': prices['plain'], 'twin': prices['twin']},
            'levels': variants, 'galleryHeading': 'Birthstone ring gallery',
            'gallery': [{'src': 'img/real-1.jpg', 'w': 1200, 'h': 878, 'alt': 'Birthstone wrap rings, worn'}, {'src': 'img/real-2.jpg', 'w': 500, 'h': 480, 'alt': 'Birthstone wrap ring, worn'},
                        {'src': 'img/studio/ring-4.jpg', 'w': 900, 'h': 900, 'alt': 'Four-wrap ring'}, {'src': 'img/studio/ring-3.jpg', 'w': 900, 'h': 900, 'alt': 'Three-wrap ring'}],
            'assets': {n: 'img/' + n.replace('-', '/', 2) if n != 'bottom-shadow.png' else 'img/bottom/shadow.png' for n in names}}
    preview = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shop preview (local test only)</title>
<!-- A stand-in store page: a sticky header and deliberately hostile theme styles, to prove the studio is isolated. -->
<style>
body{margin:0; font-family:Comic Sans MS, cursive; color:purple; letter-spacing:.3em; text-transform:lowercase}
header.theme{position:sticky; top:0; height:72px; background:#222; color:#fff; display:flex; align-items:center; padding:0 24px; z-index:100}
button{background:red !important; border-radius:30px; padding:40px} img{max-width:20px; border:4px solid lime} h1{font-size:90px; color:red}
select{font-size:40px} p{margin:60px} *{box-sizing:content-box}
</style>
<header class="theme">Stand-in store header (sticky, 72px)</header>
<script>window.__cart = []; const realFetch = window.fetch;
window.fetch = (url, opt) => String(url).includes('/cart/add') ? (window.__cart.push(JSON.parse(opt.body)), Promise.resolve(new Response('{}', {status:200}))) : realFetch(url, opt);</script>
""" + page('"test"', 'test', 72, json.dumps(mock), '', '') + '<footer style="height:300px;background:#eee">Stand-in store footer</footer></html>\n'
    (REPO / 'shop-preview.html').write_text(preview)
    print('csv rows', len(levels), f'(${lo:,} to ${hi:,}); reachable prices', len(reach), f'(${min(reach):,} to ${max(reach):,}); preview written')
