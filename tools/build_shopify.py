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
    {"type": "text", "id": "gallery_heading", "label": "Heading over the photos", "default": "More birthstone rings"},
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
            'levels': variants, 'galleryHeading': 'More birthstone rings',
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
