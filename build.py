#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py - static site generator for the India Hair Transplant & Dental Implant
cost finder. Standard library only (csv, os, json, html, datetime, collections, math).

Usage:   python build.py            (reads ./data.csv, writes ./dist/)

Expected data.csv columns (header names are matched case-insensitively; several
aliases are accepted, missing optional columns fall back to sensible defaults):
    slug, city, treatment, price_range, pincode, turnaround
Optional: city_slug, state, category (hair/dental), phone
"""

import csv
import datetime
import html
import json
import math
import os
from collections import OrderedDict, defaultdict

# --------------------------------------------------------------------------
# LOCKED CONSTANTS
# --------------------------------------------------------------------------
SITE_URL = "https://clinic-cost-finder.pages.dev"
SITE_NAME = "India Hair Transplant & Dental Implant Cost Calculator – Verified Clinics Index"
DEFAULT_PHONE = "919827060887"
DISPLAY_PHONE = "+91 9827060887"
VIP_COUPON = "VIP150CLINIC"

TEL_LINK = "tel:+919827060887"
WA_BASE = "https://wa.me/919827060887"

# Badge wording. Change only if you have actually verified the clinics listed.
CREDENTIAL_BADGE = "Check NMC/DCI Registration Before Booking"

SISTER_PORTALS = [
    ("Bhubaneswar Dental Care", "https://bbsr-dentalcare.netlify.app/"),
    ("Bhubaneswar IVF Clinics", "https://bbsr-ivfclinic.netlify.app/"),
    ("Kota PG Finder", "https://kota-pgfinder.pages.dev/"),
    ("Indore PG Finder", "https://indore-pgfinder.pages.dev/"),
    ("Lucknow PG Finder", "https://lucknow-pgfinder.pages.dev/"),
]

DATA_FILE = "data.csv"
OUT_DIR = "dist"
SITEMAP_COUNT = 5

TODAY = datetime.date.today()
TODAY_ISO = TODAY.isoformat()
TODAY_LONG = "%d %s %d" % (TODAY.day, TODAY.strftime("%B"), TODAY.year)

HAIR_WORDS = ("hair", "graft", "fue", "dhi", "prp", "scalp", "bald", "beard", "eyebrow", "follic")

DEFAULT_HAIR = (30.0, 55.0)          # INR per graft: standard, premium
DEFAULT_DENTAL = (28000.0, 48000.0)  # INR per implant: standard, premium


# --------------------------------------------------------------------------
# HELPERS
# --------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def slugify(s):
    out, dash = [], False
    for ch in str(s).strip().lower():
        if ch.isalnum():
            out.append(ch)
            dash = False
        elif not dash and out:
            out.append("-")
            dash = True
    return "".join(out).strip("-")


def nums(s):
    out, cur = [], ""
    for ch in str(s) + " ":
        if ch.isdigit() or (ch in ",." and cur):
            cur += ch
        else:
            if cur:
                c = cur.replace(",", "").rstrip(".")
                try:
                    out.append(float(c))
                except ValueError:
                    pass
                cur = ""
    return out


def js_json(obj):
    """JSON safe to embed inside a <script> tag."""
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            .replace("</", "<\\/").replace("<!--", "<\\!--")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def pick(row, *names, default=""):
    for n in names:
        v = row.get(n)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return default


def inr(n):
    """Indian digit grouping, e.g. 1234567 -> 12,34,567."""
    n = int(round(n))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + s


# --------------------------------------------------------------------------
# DATA LOADING
# --------------------------------------------------------------------------
def load_rows():
    if not os.path.isfile(DATA_FILE):
        raise SystemExit("ERROR: %s not found next to build.py" % DATA_FILE)
    rows, seen = [], set()
    with open(DATA_FILE, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            r = {(k or "").strip().lower().replace(" ", "_"): (v or "").strip()
                 for k, v in raw.items()}
            city = pick(r, "city", "city_name", "location")
            treatment = pick(r, "treatment", "treatment_name", "service", "procedure")
            if not city or not treatment:
                continue
            city_slug = slugify(pick(r, "city_slug", default=city))
            slug = slugify(pick(r, "slug", "url_slug", default=treatment + "-" + city))
            if not slug or slug in seen:
                base, i = slug or slugify(treatment + "-" + city), 2
                while ("%s-%d" % (base, i)) in seen:
                    i += 1
                slug = "%s-%d" % (base, i)
            seen.add(slug)

            cat = pick(r, "category", "type").lower()
            if cat not in ("hair", "dental"):
                low = treatment.lower()
                cat = "hair" if any(w in low for w in HAIR_WORDS) else "dental"

            price_range = pick(r, "price_range", "price", "cost_range", "cost",
                               default="Contact clinic for exact quote")
            pn = nums(price_range)
            defaults = DEFAULT_HAIR if cat == "hair" else DEFAULT_DENTAL
            std, prem = defaults
            if cat == "hair" and pn and 5 <= pn[0] <= 500:
                std = pn[0]
                prem = pn[1] if len(pn) > 1 and pn[1] > pn[0] and pn[1] <= 1000 else round(std * 1.6, 1)
            elif cat == "dental" and pn and pn[0] >= 5000:
                std = pn[0]
                prem = pn[1] if len(pn) > 1 and pn[1] > pn[0] else round(std * 1.6)

            rows.append({
                "slug": slug,
                "city": city,
                "city_slug": city_slug,
                "state": pick(r, "state", "region"),
                "treatment": treatment,
                "category": cat,
                "price_range": price_range,
                "pincode": pick(r, "pincode", "pin", "pin_code", default="NA"),
                "turnaround": pick(r, "turnaround", "turnaround_time", "duration", default="Same-week consultation"),
                "std": std,
                "prem": prem,
            })
    if not rows:
        raise SystemExit("ERROR: no usable rows in %s" % DATA_FILE)
    return rows


# --------------------------------------------------------------------------
# ASSETS (shared CSS / JS - kept external so each HTML page stays tiny)
# --------------------------------------------------------------------------
CSS = r"""
:root{--g:#0b7a4b;--gd:#075c38;--b:#0f3d5e;--o:#ff7a00;--bg:#f5f8fa;--t:#1b2a35;--m:#5a6b78;--r:#d62839;--w:#fff;--bd:#dfe6ea}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--t);background:var(--bg);padding-bottom:70px}
a{color:var(--b)}.wrap{max-width:980px;margin:0 auto;padding:0 14px}
header.top{background:var(--b);color:#fff;padding:10px 0}header.top a{color:#fff;text-decoration:none;font-weight:700}
.crumbs{font-size:13px;color:var(--m);padding:10px 0}.crumbs a{text-decoration:none}
h1{font-size:26px;line-height:1.25;margin:6px 0 10px}h2{font-size:20px;margin:0 0 10px}
.card{background:var(--w);border:1px solid var(--bd);border-radius:12px;padding:16px;margin:14px 0}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 12px}
.badge{font-size:12px;font-weight:600;padding:4px 10px;border-radius:99px;background:#e6f4ec;color:var(--gd)}
.badge.alt{background:#fff1e0;color:#a35200}
.quick{border-left:5px solid var(--g);background:#f0faf4}
.quick p{margin:6px 0}.quick .big{font-size:18px;font-weight:700}
.calc label{display:block;font-weight:600;margin:12px 0 4px}
.calc input[type=range]{width:100%}.row{display:flex;flex-wrap:wrap;gap:8px}
.seg{flex:1 1 140px;border:2px solid var(--bd);border-radius:10px;padding:10px;text-align:center;cursor:pointer;background:#fff;font-weight:600;font-size:14px}
.seg.on{border-color:var(--g);background:#e6f4ec;color:var(--gd)}
.out{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0}
.out div{background:var(--b);color:#fff;border-radius:10px;padding:12px;text-align:center}
.out b{display:block;font-size:22px}.out span{font-size:12px;opacity:.85}
.btn{display:block;text-align:center;text-decoration:none;font-weight:700;padding:13px 16px;border-radius:10px;border:0;cursor:pointer;font-size:16px;width:100%;color:#fff;background:var(--g)}
.btn.wa{background:#1fa855}.btn.call{background:var(--b)}.btn.org{background:var(--o)}.btn[disabled]{opacity:.6}
.sponsor{border:2px dashed var(--r);background:#fff5f5}.sponsor h2{color:var(--r)}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{border:1px solid var(--bd);padding:8px;text-align:left;vertical-align:top}th{background:#eef3f6}
ul.links{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
ul.links a{display:block;padding:9px 11px;background:#fff;border:1px solid var(--bd);border-radius:8px;text-decoration:none;font-size:14px}
.coupon{display:none;margin-top:10px;padding:12px;border:2px dashed var(--g);border-radius:10px;background:#f0faf4;text-align:center}
.coupon code{font-size:22px;font-weight:800;letter-spacing:1px}
input.s{width:100%;padding:13px;font-size:16px;border:2px solid var(--bd);border-radius:10px}
#res a{display:block;padding:8px 10px;border-bottom:1px solid var(--bd);text-decoration:none}
.small{font-size:12px;color:var(--m)}footer{padding:20px 0;font-size:13px;color:var(--m)}
.sticky{position:fixed;left:0;right:0;bottom:0;display:flex;gap:8px;padding:8px;background:#fff;border-top:1px solid var(--bd);z-index:50}
.sticky a{flex:1;padding:12px;font-size:15px}
@media(min-width:769px){.sticky{display:none}body{padding-bottom:0}}
"""

JS = r"""
(function(){
'use strict';
var P=window.PAGE||{};
var S=window.SPONSORS||{};
var sp=S[P.citySlug]||null;
var phone=(sp&&sp.phone)?String(sp.phone).replace(/\D/g,''):P.phone;
var unlocked=false;
function $(id){return document.getElementById(id);}
function wa(t){return 'https://wa.me/'+phone+'?text='+encodeURIComponent(t);}
function money(n){return '\u20B9'+Math.round(n).toLocaleString('en-IN');}
function sfx(){return unlocked?' | Coupon: '+P.coupon:'';}

/* freshness date */
var fd=$('freshDate');
if(fd){try{fd.textContent=new Date().toLocaleDateString('en-IN',{day:'numeric',month:'long',year:'numeric'});}catch(e){}}

/* sponsor override */
if(sp){
  var sn=$('sponsorName');
  if(sn&&sp.name){sn.textContent='Sponsored by '+sp.name+' \u2013 exclusive clinic partner for '+P.city;}
  var sb=$('sponsorBody');
  if(sb&&sp.name){sb.textContent='Enquiries from this page are routed directly to '+sp.name+'.';}
  var sc=$('sponsorClaim');
  if(sc){sc.style.display='none';}
}
var tels=document.querySelectorAll('.js-tel');
for(var i=0;i<tels.length;i++){tels[i].href='tel:+'+phone;}

/* calculator */
var st={tier:0,emi:6,lead:'',visit:''};
function calc(){
  var qty=$('qty');if(!qty)return null;
  var n=parseInt(qty.value,10);
  var rate=st.tier===0?P.std:P.prem;
  var total=n*rate;
  var emi=total/st.emi;
  $('qtyVal').textContent=n.toLocaleString('en-IN')+' '+(P.cat==='hair'?'grafts':(n===1?'implant':'implants'));
  $('total').textContent=money(total);
  $('emiAmt').textContent=money(emi);
  $('emiLbl').textContent='per month \u00D7 '+st.emi+' months (0% EMI)';
  var tn=(P.cat==='hair')?(st.tier===0?'Standard FUE':'Sapphire DHI'):(st.tier===0?'Standard Titanium':'Sapphire/Zirconia Premium');
  return 'Hello, I want an exact quote for '+P.treatment+' in '+P.city+'. Quantity: '+$('qtyVal').textContent+', Technique: '+tn+', Estimated total: '+money(total)+', 0% EMI: '+st.emi+' months ('+money(emi)+'/month).'+sfx();
}
function refresh(){
  var m=calc();
  var cb=$('calcWa');if(cb&&m){cb.href=wa(m);}
  var lb=$('leadWa');
  if(lb){
    var msg='Hello, I am looking for '+P.treatment+' in '+P.city+'.'+(st.lead?' Concern: '+st.lead+'.':'')+(st.visit?' Preferred visit: '+st.visit+'.':'')+sfx();
    lb.href=wa(msg);
    lb.style.opacity=(st.lead&&st.visit)?'1':'.6';
  }
  var els=document.querySelectorAll('.js-wa');
  for(var i=0;i<els.length;i++){
    var d=els[i].getAttribute('data-msg');
    if(d){els[i].href=wa(d+sfx());}
  }
}
function seg(group,cb){
  var el=$(group);if(!el)return;
  var b=el.querySelectorAll('.seg');
  for(var i=0;i<b.length;i++){(function(x){
    x.addEventListener('click',function(){
      for(var j=0;j<b.length;j++){b[j].className='seg';}
      x.className='seg on';cb(x.getAttribute('data-v'));refresh();
    });
  })(b[i]);}
}
var q=$('qty');if(q){q.addEventListener('input',refresh);}
seg('tier',function(v){st.tier=parseInt(v,10);});
seg('emiSel',function(v){st.emi=parseInt(v,10);});
seg('leadStep1',function(v){st.lead=v;});
seg('leadStep2',function(v){st.visit=v;});

/* viral coupon unlock */
var sh=$('shareBtn');
if(sh){
  sh.addEventListener('click',function(){
    var txt='\uD83D\uDCCB '+P.treatment+' cost guide for '+P.city+' \u2013 verified rate comparison: '+P.url;
    window.open('https://wa.me/?text='+encodeURIComponent(txt),'_blank','noopener');
    sh.disabled=true;$('shareMsg').textContent='Unlocking your coupon\u2026';
    setTimeout(function(){
      unlocked=true;
      $('couponBox').style.display='block';
      $('shareMsg').textContent='Unlocked! Coupon auto-attached to your WhatsApp enquiry.';
      refresh();
    },2500);
  });
}
refresh();

/* homepage search (lazy-loaded index) */
var si=$('search');
if(si){
  var idx=null,loading=false;
  function load(cb){
    if(idx){cb();return;}
    if(loading)return;loading=true;
    fetch('/assets/search.json').then(function(r){return r.json();}).then(function(d){idx=d;cb();}).catch(function(){loading=false;});
  }
  function run(){
    var v=si.value.toLowerCase().trim(),out=$('res');
    if(v.length<2){out.innerHTML='';return;}
    var parts=v.split(/\s+/),n=0,h='';
    for(var i=0;i<idx.length&&n<20;i++){
      var s=(idx[i][0]+' '+idx[i][1]).toLowerCase(),ok=true;
      for(var j=0;j<parts.length;j++){if(s.indexOf(parts[j])<0){ok=false;break;}}
      if(ok){n++;h+='<a href="/'+idx[i][2]+'/">'+idx[i][1].replace(/</g,'&lt;')+' \u2013 '+idx[i][0].replace(/</g,'&lt;')+'</a>';}
    }
    out.innerHTML=h||'<p class="small">No match. Try a city name like "Delhi" or "hair transplant".</p>';
  }
  si.addEventListener('focus',function(){load(function(){});});
  si.addEventListener('input',function(){load(run);});
}
})();
"""

SPONSORS_JS = """/* Clinic sponsor overrides - edit freely, no rebuild needed.
   Key = city slug (see dist/city-<slug>/), phone = digits with country code.
   Example:
   SPONSORS["bhubaneswar"] = {name: "Smile Care Dental", phone: "919999999999"};
*/
var SPONSORS = {};
"""

ROBOTS = "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE_URL


# --------------------------------------------------------------------------
# HTML BUILDING BLOCKS
# --------------------------------------------------------------------------
def head(title, desc, canonical, extra_ld=None, page_cfg=None, og_type="website"):
    ld = ""
    for blob in (extra_ld or []):
        ld += '<script type="application/ld+json">%s</script>\n' % js_json(blob)
    cfg = '<script>window.PAGE=%s;</script>\n' % js_json(page_cfg) if page_cfg else ""
    return (
        '<!DOCTYPE html>\n<html lang="en-IN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>%s</title>\n<meta name="description" content="%s">\n'
        '<link rel="canonical" href="%s" />\n'
        '<meta property="og:type" content="%s">\n<meta property="og:title" content="%s">\n'
        '<meta property="og:description" content="%s">\n<meta property="og:url" content="%s">\n'
        '<meta property="og:site_name" content="%s">\n<meta name="twitter:card" content="summary">\n'
        '<link rel="stylesheet" href="/assets/style.css">\n%s%s</head>\n'
        % (esc(title), esc(desc), esc(canonical), og_type, esc(title), esc(desc),
           esc(canonical), esc(SITE_NAME), ld, cfg)
    )


def top_bar():
    return ('<header class="top"><div class="wrap"><a href="/">%s</a></div></header>\n'
            % esc("India Clinic Cost Finder"))


def sticky_cta(msg):
    return ('<div class="sticky"><a class="btn call js-tel" href="%s">&#128222; Call Now</a>'
            '<a class="btn wa js-wa" data-msg="%s" href="%s?text=%s">WhatsApp</a></div>\n'
            % (TEL_LINK, esc(msg), WA_BASE, url_quote(msg)))


def url_quote(s):
    safe = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"
    return "".join(c if c in safe else "".join("%%%02X" % b for b in c.encode("utf-8")) for c in s)


def scripts():
    return ('<script src="/sponsors.js" defer></script>\n<script src="/assets/app.js" defer></script>\n')


def footer():
    return ('<footer><div class="wrap"><p>%s</p><p>Rates are indicative market ranges, not an offer. '
            'Always confirm the final quote, surgeon credentials and registration with the clinic before booking. '
            'This site is an independent information index and does not provide medical advice.</p></div></footer>\n'
            % esc(SITE_NAME))


# --------------------------------------------------------------------------
# PAGE BUILDERS
# --------------------------------------------------------------------------
def build_landing(row, same_city, nearby_links, city_rows_count):
    city, treat, slug = row["city"], row["treatment"], row["slug"]
    url = "%s/%s/" % (SITE_URL, slug)
    hub_url = "%s/city-%s/" % (SITE_URL, row["city_slug"])
    hair = row["category"] == "hair"
    title = "%s Cost in %s (%s) – Price, EMI & Quote" % (treat, city, TODAY.year)
    if len(title) > 70:
        title = "%s Cost in %s – Price & 0%% EMI" % (treat, city)
    desc = ("%s cost in %s: %s. Pincode %s, %s. Use the live %s calculator, compare direct clinic vs "
            "aggregator pricing and get a free WhatsApp quote." %
            (treat, city, row["price_range"], row["pincode"], row["turnaround"],
             "graft" if hair else "implant"))

    faq = [
        ("What is the cost of %s in %s?" % (treat, city),
         "The typical price range for %s in %s is %s. The final amount depends on the %s, technique and clinic."
         % (treat, city, row["price_range"], "number of grafts" if hair else "number of implants")),
        ("Is 0%% EMI available for %s in %s?" % (treat, city),
         "Many clinics offer 0% EMI over 6, 9 or 12 months. Use the calculator on this page to estimate the monthly instalment."),
        ("How long does %s take in %s?" % (treat, city),
         "Typical turnaround: %s. Your surgeon will confirm the schedule after assessment." % row["turnaround"]),
    ]
    faq_ld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq],
    }
    clinic_ld = {
        "@context": "https://schema.org", "@type": "MedicalClinic",
        "name": "%s – %s" % (treat, city),
        "url": url, "telephone": "+919827060887",
        "medicalSpecialty": "Dermatology" if hair else "Dentistry",
        "priceRange": row["price_range"],
        "address": {"@type": "PostalAddress", "addressLocality": city,
                    "postalCode": row["pincode"], "addressCountry": "IN"},
    }
    cfg = {"phone": DEFAULT_PHONE, "coupon": VIP_COUPON, "city": city, "citySlug": row["city_slug"],
           "treatment": treat, "cat": row["category"], "std": row["std"], "prem": row["prem"], "url": url}

    unit = "Grafts" if hair else "Implants"
    qmin, qmax, qstep, qdef = (1000, 5000, 100, 2500) if hair else (1, 12, 1, 1)
    tier_a = "Standard FUE" if hair else "Standard Titanium"
    tier_b = "Sapphire DHI" if hair else "Sapphire / Zirconia Premium"

    step1 = ([("Hairline / Baldness Grade", "Hairline/Baldness Grade")] if hair else
             [("Missing Tooth / Full Arch", "Missing Tooth/Full Arch"), ("Smile Makeover", "Smile Makeover")])
    step1_html = "".join('<div class="seg" data-v="%s">%s</div>' % (esc(v), esc(l)) for l, v in step1)
    step2_html = "".join('<div class="seg" data-v="%s">%s</div>' % (esc(v), esc(v))
                         for v in ("This Week", "Next Week", "Free Video Assessment"))

    same_html = "".join('<li><a href="/%s/">%s in %s</a></li>' % (esc(r["slug"]), esc(r["treatment"]), esc(r["city"]))
                        for r in same_city)
    near_html = "".join('<li><a href="/%s/">%s in %s</a></li>' % (esc(s), esc(t), esc(c))
                        for (s, t, c) in nearby_links)

    gen_msg = "Hello, I want details about %s in %s." % (treat, city)
    sponsor_msg = ("Hello, I am a clinic owner. I want the exclusive %s clinic spot for %s "
                   "(all %d treatment pages)." % ("Hair Transplant / Dental", city, city_rows_count))

    h = head(title, desc, url, [faq_ld, clinic_ld], cfg, "article")
    h += '<body>\n' + top_bar() + '<main class="wrap">\n'
    h += ('<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> &rsaquo; '
          '<a href="/city-%s/">%s</a> &rsaquo; %s</nav>\n' % (esc(row["city_slug"]), esc(city), esc(treat)))
    h += '<h1>%s Cost in %s</h1>\n' % (esc(treat), esc(city))
    h += ('<div class="badges"><span class="badge">Package Rates Verified: <span id="freshDate">%s</span></span>'
          '<span class="badge alt">%s</span></div>\n' % (esc(TODAY_LONG), esc(CREDENTIAL_BADGE)))

    h += ('<section class="card quick"><h2>Quick Answer</h2>'
          '<p class="big">%s in %s costs %s.</p>'
          '<p><b>Pincode:</b> %s &nbsp;|&nbsp; <b>Turnaround:</b> %s</p>'
          '<p>&#10003; Direct clinic booking &ndash; zero middleman, no aggregator markup on the quote you receive.</p></section>\n'
          % (esc(treat), esc(city), esc(row["price_range"]), esc(row["pincode"]), esc(row["turnaround"])))

    h += ('<section class="card calc" id="calculator"><h2>Live %s &amp; 0%% EMI Calculator</h2>'
          '<label for="qty">Number of %s: <span id="qtyVal"></span></label>'
          '<input type="range" id="qty" min="%d" max="%d" step="%d" value="%d">'
          '<label>Technique tier</label><div class="row" id="tier">'
          '<div class="seg on" data-v="0">%s</div><div class="seg" data-v="1">%s</div></div>'
          '<label>0%% EMI tenure</label><div class="row" id="emiSel">'
          '<div class="seg on" data-v="6">6 Months</div><div class="seg" data-v="9">9 Months</div>'
          '<div class="seg" data-v="12">12 Months</div></div>'
          '<div class="out"><div><span>Total Package Cost</span><b id="total">&#8377;0</b></div>'
          '<div><span id="emiLbl">per month</span><b id="emiAmt">&#8377;0</b></div></div>'
          '<a id="calcWa" class="btn wa" href="%s">Get Exact Treatment Quote on WhatsApp &#10145;</a>'
          '<p class="small">Estimate only, based on indicative per-%s rates. Final price is confirmed after clinical assessment.</p>'
          '</section>\n'
          % ("Graft" if hair else "Implant", unit.lower(), qmin, qmax, qstep, qdef,
             esc(tier_a), esc(tier_b), WA_BASE, "graft" if hair else "implant"))

    h += ('<section class="card"><h2>Get a Pre-Filled WhatsApp Quote</h2>'
          '<p><b>Step 1:</b> Select your concern</p><div class="row" id="leadStep1">%s</div>'
          '<p><b>Step 2:</b> Preferred visit</p><div class="row" id="leadStep2">%s</div><br>'
          '<a id="leadWa" class="btn wa" href="%s">Send My Enquiry on WhatsApp &#10145;</a></section>\n'
          % (step1_html, step2_html, WA_BASE))

    h += ('<section class="card sponsor"><h2 id="sponsorName">&#9888; ONLY 1 EXCLUSIVE CLINIC SPOT LEFT FOR %s</h2>'
          '<p id="sponsorBody">Clinic owner? Hair Transplant &amp; Dental clinic wale, dhyan dein: %d pages ka monopoly, '
          'seedha high-intent patient enquiries WhatsApp par, zero commission.</p>'
          '<a id="sponsorClaim" class="btn org js-wa" data-msg="%s" href="%s?text=%s">Claim This City Spot on WhatsApp &#10145;</a></section>\n'
          % (esc(city.upper()), city_rows_count, esc(sponsor_msg), WA_BASE, url_quote(sponsor_msg)))

    h += ('<section class="card"><h2>Direct Clinic vs Medical Aggregator</h2><table>'
          '<tr><th>Factor</th><th>Verified Direct Clinic</th><th>Medical Aggregator</th></tr>'
          '<tr><td>Billing</td><td>Transparent per-%s billing</td><td>Bundled package, hidden fees possible</td></tr>'
          '<tr><td>Surgeon credentials</td><td>Surgeon named and registration shareable</td><td>Often assigned after payment</td></tr>'
          '<tr><td>Post-op warranty</td><td>Written follow-up &amp; warranty terms</td><td>Unclear, depends on partner clinic</td></tr>'
          '<tr><td>Cost</td><td>No middleman markup</td><td>Commission added to your price</td></tr></table>'
          '<h2 style="margin-top:16px">3-Point Patient Safety Checklist</h2><ol>'
          '<li>Ask for the surgeon&rsquo;s NMC/DCI registration number and verify it on the official council register.</li>'
          '<li>Get an itemised per-%s quote in writing, including consumables and follow-ups.</li>'
          '<li>Confirm the post-op warranty and complication-handling policy before paying any advance.</li></ol></section>\n'
          % ("graft" if hair else "implant", "graft" if hair else "implant"))

    h += ('<section class="card"><h2>Share &amp; Unlock Coupon</h2>'
          '<p>Share this %s rate guide in a WhatsApp group to unlock <b>%s</b> &ndash; Free %s + &#8377;2,500 Surgery Voucher.</p>'
          '<button id="shareBtn" class="btn org" type="button">Share on WhatsApp Group &amp; Unlock</button>'
          '<p id="shareMsg" class="small"></p>'
          '<div id="couponBox" class="coupon"><code>%s</code><br>Free %s + &#8377;2,500 Surgery Voucher</div></section>\n'
          % (esc(city), VIP_COUPON, "Digital Scalp Scan" if hair else "3D Dental Scan",
             VIP_COUPON, "Digital Scalp Scan" if hair else "3D Dental Scan"))

    h += ('<section class="card"><h2>More Hair &amp; Dental Treatments in %s</h2><ul class="links">%s</ul></section>\n'
          % (esc(city), same_html))
    if near_html:
        h += ('<section class="card"><h2>Nearby Cities</h2><ul class="links">%s</ul></section>\n' % near_html)
    h += ('<section class="card"><h2>FAQ</h2>%s<p><a href="/city-%s/">All %s treatment rates &rsaquo;</a></p></section>\n'
          % ("".join("<h3>%s</h3><p>%s</p>" % (esc(q), esc(a)) for q, a in faq), esc(row["city_slug"]), esc(city)))
    h += '</main>\n' + footer() + sticky_cta(gen_msg) + scripts() + '</body>\n</html>\n'
    return h


def build_city_hub(city, city_slug, rows, all_cities):
    url = "%s/city-%s/" % (SITE_URL, city_slug)
    title = "Hair Transplant & Dental Implant Cost in %s – %d Treatment Rates" % (city, len(rows))
    desc = ("Compare %d hair transplant and dental treatment rates in %s. Per-graft and per-implant "
            "pricing, 0%% EMI calculators and direct WhatsApp quotes." % (len(rows), city))
    cfg = {"phone": DEFAULT_PHONE, "coupon": VIP_COUPON, "city": city, "citySlug": city_slug,
           "treatment": "Hair/Dental treatment", "cat": "hair", "std": 0, "prem": 0, "url": url}
    hair = [r for r in rows if r["category"] == "hair"]
    dental = [r for r in rows if r["category"] == "dental"]

    def lst(rs):
        return "".join('<li><a href="/%s/">%s <span class="small">&ndash; %s</span></a></li>'
                       % (esc(r["slug"]), esc(r["treatment"]), esc(r["price_range"])) for r in rs)

    msg = "Hello, I want treatment cost details in %s." % city
    h = head(title, desc, url, None, cfg)
    h += '<body>\n' + top_bar() + '<main class="wrap">\n'
    h += '<nav class="crumbs"><a href="/">Home</a> &rsaquo; %s</nav>\n' % esc(city)
    h += '<h1>Hair Transplant &amp; Dental Implant Cost in %s</h1>\n' % esc(city)
    h += ('<div class="badges"><span class="badge">Rates Verified: <span id="freshDate">%s</span></span>'
          '<span class="badge alt">%s</span></div>\n' % (esc(TODAY_LONG), esc(CREDENTIAL_BADGE)))
    h += ('<div class="row"><a class="btn call js-tel" href="%s">&#128222; Call %s</a>'
          '<a class="btn wa js-wa" data-msg="%s" href="%s?text=%s">WhatsApp Quote</a></div>\n'
          % (TEL_LINK, esc(DISPLAY_PHONE), esc(msg), WA_BASE, url_quote(msg)))
    if hair:
        h += '<section class="card"><h2>Hair Treatments in %s (%d)</h2><ul class="links">%s</ul></section>\n' % (esc(city), len(hair), lst(hair))
    if dental:
        h += '<section class="card"><h2>Dental Treatments in %s (%d)</h2><ul class="links">%s</ul></section>\n' % (esc(city), len(dental), lst(dental))
    others = "".join('<li><a href="/city-%s/">%s</a></li>' % (esc(s), esc(c)) for c, s in all_cities if s != city_slug)
    h += '<section class="card"><h2>Other Cities</h2><ul class="links">%s</ul></section>\n' % others
    h += '</main>\n' + footer() + sticky_cta(msg) + scripts() + '</body>\n</html>\n'
    return h


def build_home(rows, cities):
    url = SITE_URL + "/"
    hair_rates = [r["std"] for r in rows if r["category"] == "hair"]
    dental_rates = [r["std"] for r in rows if r["category"] == "dental"]

    def avg(a, d):
        return sum(a) / len(a) if a else d

    hair_avg, dental_avg = avg(hair_rates, DEFAULT_HAIR[0]), avg(dental_rates, DEFAULT_DENTAL[0])
    desc = ("Compare hair transplant per-graft and dental implant costs across %d Indian cities. "
            "%s treatment pages, live 0%% EMI calculator and direct WhatsApp quotes." % (len(cities), inr(len(rows))))
    cfg = {"phone": DEFAULT_PHONE, "coupon": VIP_COUPON, "city": "India", "citySlug": "",
           "treatment": "Hair/Dental treatment", "cat": "hair", "std": 0, "prem": 0, "url": url}
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": url}]

    def top_treatments(cat, n=6):
        cnt, first = defaultdict(int), {}
        for r in rows:
            if r["category"] == cat:
                cnt[r["treatment"]] += 1
                first.setdefault(r["treatment"], r["slug"])
        best = sorted(cnt, key=lambda t: (-cnt[t], t))[:n]
        return "".join('<li><a href="/%s/">%s</a></li>' % (esc(first[t]), esc(t)) for t in best)

    msg = "Hello, I want treatment cost details."
    h = head(SITE_NAME, desc, url, ld, cfg)
    h += '<body>\n' + top_bar() + '<main class="wrap">\n'
    h += '<h1>%s</h1>\n' % esc(SITE_NAME)
    h += ('<div class="badges"><span class="badge">Rates Updated: <span id="freshDate">%s</span></span>'
          '<span class="badge alt">%s</span></div>\n' % (esc(TODAY_LONG), esc(CREDENTIAL_BADGE)))
    h += ('<section class="card"><h2>Search City or Treatment</h2>'
          '<input id="search" class="s" type="search" placeholder="e.g. Delhi hair transplant, Mumbai dental implant" autocomplete="off">'
          '<div id="res"></div></section>\n')
    h += ('<section class="card quick"><h2>National Rate Summary</h2>'
          '<p class="big">Hair transplant: from about &#8377;%s per graft</p>'
          '<p class="big">Dental implant: from about &#8377;%s per implant</p>'
          '<p class="small">Averages of the standard-tier indicative rates across %s treatment pages.</p>'
          '<div class="row"><a class="btn call js-tel" href="%s">&#128222; Call %s</a>'
          '<a class="btn wa js-wa" data-msg="%s" href="%s?text=%s">WhatsApp Quote</a></div></section>\n'
          % (inr(hair_avg), inr(dental_avg), inr(len(rows)), TEL_LINK, esc(DISPLAY_PHONE),
             esc(msg), WA_BASE, url_quote(msg)))
    h += ('<section class="card"><h2>Top Hair Treatments</h2><ul class="links">%s</ul>'
          '<h2 style="margin-top:14px">Top Dental Treatments</h2><ul class="links">%s</ul></section>\n'
          % (top_treatments("hair"), top_treatments("dental")))
    h += ('<section class="card"><h2>All %d City Hubs</h2><ul class="links">%s</ul></section>\n'
          % (len(cities), "".join('<li><a href="/city-%s/">%s</a></li>' % (esc(s), esc(c)) for c, s in cities)))
    h += ('<section class="card"><h2>Our Sister Portals</h2><ul class="links">%s</ul></section>\n'
          % "".join('<li><a href="%s" rel="noopener">%s</a></li>' % (esc(u), esc(n)) for n, u in SISTER_PORTALS))
    h += '</main>\n' + footer() + sticky_cta(msg) + scripts() + '</body>\n</html>\n'
    return h


# --------------------------------------------------------------------------
# SITEMAPS
# --------------------------------------------------------------------------
def write_sitemaps(urls):
    chunk = max(1, math.ceil(len(urls) / float(SITEMAP_COUNT)))
    for i in range(SITEMAP_COUNT):
        part = urls[i * chunk:(i + 1) * chunk]
        body = "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (esc(u), TODAY_ISO) for u in part)
        write(os.path.join(OUT_DIR, "sitemap-%d.xml" % (i + 1)),
              '<?xml version="1.0" encoding="UTF-8"?>\n'
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % body)
    idx = "".join("<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>\n"
                  % (SITE_URL, i, TODAY_ISO) for i in range(1, SITEMAP_COUNT + 1))
    write(os.path.join(OUT_DIR, "sitemap.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</sitemapindex>\n' % idx)


# --------------------------------------------------------------------------
# MAIN
# --------------------------------------------------------------------------
def main():
    rows = load_rows()

    by_city = OrderedDict()
    city_names, city_state = {}, {}
    for r in sorted(rows, key=lambda x: (x["city"].lower(), x["treatment"].lower())):
        by_city.setdefault(r["city_slug"], []).append(r)
        city_names[r["city_slug"]] = r["city"]
        city_state.setdefault(r["city_slug"], r["state"])
    cities = [(city_names[s], s) for s in by_city]  # (name, slug) alphabetical
    slugs = list(by_city.keys())

    # nearby cities: same state first, then alphabetical neighbours
    nearby = {}
    for i, s in enumerate(slugs):
        cand = [o for o in slugs if o != s and city_state[s] and city_state[o] == city_state[s]]
        step = 1
        while len(cand) < 4 and step < len(slugs):
            for o in (slugs[(i + step) % len(slugs)], slugs[(i - step) % len(slugs)]):
                if o != s and o not in cand and len(cand) < 4:
                    cand.append(o)
            step += 1
        nearby[s] = cand[:4]

    lookup = {(r["city_slug"], r["treatment"]): r for r in rows}

    # assets
    write(os.path.join(OUT_DIR, "assets", "style.css"), CSS.strip() + "\n")
    write(os.path.join(OUT_DIR, "assets", "app.js"), JS.strip() + "\n")
    sp_path = os.path.join(OUT_DIR, "sponsors.js")
    if not os.path.isfile(sp_path):  # never overwrite live sponsor edits
        write(sp_path, SPONSORS_JS)
    write(os.path.join(OUT_DIR, "robots.txt"), ROBOTS)
    write(os.path.join(OUT_DIR, "assets", "search.json"),
          js_json([[r["city"], r["treatment"], r["slug"]] for r in rows]))

    urls = [SITE_URL + "/"]

    # landing pages
    for s, crow in by_city.items():
        n = len(crow)
        for i, r in enumerate(crow):
            same = [crow[(i + k) % n] for k in range(1, min(4, n - 1) + 1)] if n > 1 else []
            near = []
            for o in nearby[s]:
                t = lookup.get((o, r["treatment"])) or by_city[o][0]
                near.append((t["slug"], t["treatment"], t["city"]))
            write(os.path.join(OUT_DIR, r["slug"], "index.html"), build_landing(r, same, near, n))

    # city hubs
    for name, s in cities:
        write(os.path.join(OUT_DIR, "city-" + s, "index.html"), build_city_hub(name, s, by_city[s], cities))
        urls.append("%s/city-%s/" % (SITE_URL, s))
    urls_hubs_done = len(urls)

    for r in rows:
        urls.append("%s/%s/" % (SITE_URL, r["slug"]))

    # home
    write(os.path.join(OUT_DIR, "index.html"), build_home(rows, cities))

    write_sitemaps(urls)
    print("Built %d landing pages, %d city hubs, 1 homepage -> %d URLs in %d sitemaps (dist/)."
          % (len(rows), urls_hubs_done - 1, len(urls), SITEMAP_COUNT))


if __name__ == "__main__":
    main()
