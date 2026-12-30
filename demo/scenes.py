"""Flat illustrations standing in for travel photos, as SVG. Everything here is drawn, nothing is a real photo."""
import math

SKIES = [("#8FC1D4", "#DDEDEA"), ("#456A78", "#E6BCB6"), ("#1E2A44", "#5E6F9C"), ("#6E9E97", "#E3E5B0")]
INK = "#1E2F3A"


def svg(w, h, body, defs=""):
    return w, h, f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{defs}</defs>{body}</svg>'


def grad(name, top, bottom):
    return f'<linearGradient id="{name}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'


def cloud(x, y, s, fill="#fff", o=.8):
    return (f'<g transform="translate({x:.0f} {y:.0f}) scale({s:.2f})" fill="{fill}" opacity="{o}"><ellipse rx="120" ry="26"/>'
            '<circle cx="-46" cy="-18" r="34"/><circle cx="6" cy="-34" r="46"/><circle cx="58" cy="-14" r="30"/></g>')


def ridge(rng, w, base, height, step, fill):
    pts, x = [f"0,{base + 900}"], 0
    while x <= w + step:
        pts.append(f"{x:.0f},{base - rng.random() * height:.0f}")
        x += step * (.6 + rng.random() * .8)
    return f'<polygon fill="{fill}" points="{" ".join(pts)} {w + 400},{base + 900}"/>'


def stars(rng, w, h, n):
    return "".join(f'<circle cx="{rng.random() * w:.0f}" cy="{rng.random() * h:.0f}" r="{1 + rng.random() * 2:.1f}" fill="#fff" opacity="{.3 + rng.random() * .6:.2f}"/>' for _ in range(n))


def window(rng, f, a):
    top, low = rng.choice(SKIES)
    night = top == "#1E2A44"
    clouds = "".join(cloud(rng.random() * 800, 640 + rng.random() * 330, .8 + rng.random() * 1.3, "#C9D3E6" if night else "#fff", .45 if night else .85) for _ in range(12))
    sky = f'<rect width="800" height="1060" fill="url(#s)"/>{stars(rng, 800, 560, 70) if night else ""}<circle cx="560" cy="330" r="52" fill="#FFF8DC" opacity=".9"/>{clouds}'
    wing = '<path d="M-20 900 L520 610 L640 585 L600 640 L300 980 L-20 1060Z" fill="#DCE4E4"/><path d="M-20 960 L560 628 L600 640 L300 980 L-20 1060Z" fill="#AEBDC0"/><path d="M610 592 L668 470 L690 470 L648 606Z" fill="#5E948C"/>'
    return svg(800, 1060, '<rect width="800" height="1060" fill="#D9DEDC"/><rect x="70" y="60" width="660" height="940" rx="270" fill="#BCC6C4"/>'
               f'<g clip-path="url(#c)">{sky}{wing}</g><rect x="118" y="110" width="564" height="840" rx="236" fill="none" stroke="#F4F6F5" stroke-width="18"/>',
               grad("s", top, low) + '<clipPath id="c"><rect x="118" y="110" width="564" height="840" rx="236"/></clipPath>')


def boarding(rng, f, a):
    x, bars = 0, []
    while x < 520:
        n = rng.choice([4, 6, 10])
        bars.append(f'<rect x="{110 + x}" y="560" width="{n}" height="86" fill="{INK}"/>')
        x += n + rng.choice([5, 8, 12])
    t = lambda x, y, s, v, c=INK, w=800: f'<text x="{x}" y="{y}" font-size="{s}" fill="{c}" font-weight="{w}" font-family="Manrope,Arial,sans-serif">{v}</text>'
    lab = lambda x, y, k, v: t(x, y, 19, k, "#5F7278", 700) + t(x, y + 42, 36, v)
    o, d = f["o"], f["d"]
    body = (f'<rect width="1200" height="800" fill="url(#t)"/><g transform="rotate(-3 600 400)"><rect x="66" y="96" width="1070" height="620" rx="34" fill="#000" opacity=".18"/>'
            f'<rect x="60" y="84" width="1070" height="620" rx="34" fill="#FBFCFA"/><path d="M60 190V118a34 34 0 0 1 34-34H1096a34 34 0 0 1 34 34V190Z" fill="#2F6F66"/>'
            + t(110, 153, 40, "BOARDING PASS", "#fff") + t(800, 151, 26, "SAMPLE, NOT VALID", "#E3E5B0")
            + t(110, 330, 118, o) + t(520, 330, 118, d) + f'<path d="M395 288h84m-24-22 26 22-26 22" stroke="#5E948C" stroke-width="9" fill="none"/>'
            + t(112, 372, 26, a[o]["city"], "#5F7278", 600) + t(522, 372, 26, a[d]["city"], "#5F7278", 600)
            + lab(112, 440, "PASSENGER", "ROBIN SAMPLE") + lab(522, 440, "FLIGHT", f["fn"]) + "".join(bars)
            + '<path d="M810 200V696" stroke="#B9C6C2" stroke-width="4" stroke-dasharray="4 14"/>'
            + lab(850, 260, "DATE", f["date"]) + lab(850, 360, "CLASS", f["cabin"].replace(" Economy", "").upper()) + lab(850, 460, "SEAT", f"{rng.randint(1, 40)}{rng.choice('ACDFK')}")
            + lab(850, 560, "GATE", f"{rng.choice('ABC')}{rng.randint(1, 40)}") + '</g>')
    return svg(1200, 800, body, grad("t", "#8FB3A2", "#456A78"))


def champagne(rng, f, a):
    def glass(x, s):
        dots = "".join(f'<circle cx="{-38 + rng.random() * 76:.0f}" cy="{-430 + rng.random() * 260:.0f}" r="{2 + rng.random() * 4:.1f}" fill="#fff" opacity=".8"/>' for _ in range(34))
        return (f'<g transform="translate({x} 900) scale({s})"><ellipse cy="4" rx="92" ry="16" fill="#fff" opacity=".55"/><rect x="-5" y="-150" width="10" height="150" fill="#fff" opacity=".6"/>'
                f'<path d="M-62 -540 C-66 -300 -50 -160 0 -148 C50 -160 66 -300 62 -540Z" fill="#fff" opacity=".22"/><path d="M-60 -445 C-62 -280 -46 -165 0 -156 C46 -165 62 -280 60 -445Z" fill="#EFE39A"/>{dots}'
                '<path d="M-46 -520 C-48 -340 -42 -240 -30 -200" stroke="#fff" stroke-width="7" fill="none" opacity=".7"/></g>')
    glow = "".join(f'<circle cx="{rng.random() * 800:.0f}" cy="{rng.random() * 560:.0f}" r="{24 + rng.random() * 60:.0f}" fill="{rng.choice(["#E6BCB6", "#8CBDB5", "#E3E5B0"])}" opacity=".22"/>' for _ in range(22))
    return svg(800, 1060, f'<rect width="800" height="1060" fill="url(#b)"/>{glow}<rect y="850" width="800" height="210" fill="#E3ECE8"/><rect y="850" width="800" height="10" fill="#fff"/>{glass(300, 1)}{glass(520, .94)}',
               grad("b", "#22323C", "#4F726D"))


def lounge(rng, f, a):
    top, low = rng.choice(SKIES[:2] + SKIES[3:])
    plane = '<g transform="translate(560 392) scale(1.5)" fill="#F7FAF9"><path d="M-250 6 C-210 -26 -150 -28 -60 -28 H190 L236 -96 H262 L250 -20 C252 -4 236 14 200 16 H-170 C-220 16 -246 14 -250 6Z"/><path d="M-20 4 L70 74 H104 L58 4Z" fill="#B9C9C9"/><path d="M236 -96 H262 L250 -26 H190Z" fill="#5E948C"/></g>'
    posts = "".join(f'<rect x="{x}" width="16" height="600" fill="#2F3E4C"/>' for x in (0, 292, 592, 892, 1184))
    chair = lambda x, c: f'<g transform="translate({x} 0)"><rect y="560" width="210" height="150" rx="34" fill="{c}"/><rect x="-22" y="640" width="254" height="90" rx="30" fill="{c}"/><rect x="-22" y="640" width="254" height="90" rx="30" fill="#000" opacity=".12"/><path d="M12 728v40M198 728v40" stroke="{INK}" stroke-width="9"/></g>'
    lamp = '<path d="M905 0V150" stroke="#2F3E4C" stroke-width="5"/><path d="M850 205 Q905 110 960 205Z" fill="#F5D76E"/>'
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/>{cloud(240, 170, 1)}{cloud(980, 240, .8)}<rect y="430" width="1200" height="180" fill="#9DB1B0"/>{plane}{posts}<rect y="590" width="1200" height="210" fill="#DCE6E1"/>'
               f'{chair(110, "#335A54")}{chair(430, "#C98E93")}{chair(860, "#456A78")}<ellipse cx="730" cy="690" rx="66" ry="14" fill="#fff"/><path d="M730 700v66" stroke="{INK}" stroke-width="8"/>{lamp}', grad("s", top, low))


def cabin(rng, f, a):
    glow = rng.choice(["#8CBDB5", "#E6BCB6", "#8FB3C2"])
    rows = ""
    for n in range(5):
        s = .42 + n * .19
        y = 380 + n * 84
        for side in (-1, 1):
            for k in range(2):
                x = 600 + side * (110 + k * 175) * s * 1.15
                c = "#3D5E68" if (n + k) % 2 else "#34525C"
                rows += (f'<g transform="translate({x:.0f} {y}) scale({s:.2f})"><rect x="-76" y="-60" width="152" height="250" rx="34" fill="{c}"/><rect x="-54" y="-96" width="108" height="74" rx="26" fill="#E3ECE8"/>'
                         f'<rect x="-46" y="0" width="92" height="58" rx="7" fill="#12201E"/><rect x="-41" y="5" width="82" height="48" rx="4" fill="{glow}" opacity=".75"/></g>')
    wins = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{w / 2}" fill="#DDEDEA" opacity=".9"/><rect x="{1200 - x - w}" y="{y}" width="{w}" height="{h}" rx="{w / 2}" fill="#DDEDEA" opacity=".9"/>'
                   for x, y, w, h in ((40, 330, 62, 104), (168, 322, 48, 82), (270, 316, 36, 62), (350, 312, 26, 46)))
    return svg(1200, 800, f'<rect width="1200" height="800" fill="#26343C"/><path d="M0 0H1200V170L700 290H500L0 170Z" fill="url(#g)"/><path d="M0 170 L500 290 V340 L0 470Z M1200 170 L700 290 V340 L1200 470Z" fill="#8FA5A6"/>'
               f'{wins}<path d="M0 118 L500 268 M1200 118 L700 268" stroke="{glow}" stroke-width="14"/><path d="M570 330H630L760 800H440Z" fill="#1A252B"/>{rows}', grad("g", "#E3ECE8", glow))


def skyline(rng, f, a):
    top, low = rng.choice(SKIES)
    lit = top in ("#1E2A44", "#456A78")
    out = ""
    for fill, tall in (("#7F9AA3", 380), ("#4B6672", 300), ("#2F3E4C", 220)):
        x = -20
        while x < 1200:
            w, h = 50 + rng.random() * 80, 90 + rng.random() * tall
            out += f'<rect x="{x:.0f}" y="{640 - h:.0f}" width="{w:.0f}" height="{h + 20:.0f}" fill="{fill}"/>'
            if lit:
                out += "".join(f'<rect x="{x + 9 + 15 * c:.0f}" y="{640 - h + 12 + 20 * r:.0f}" width="7" height="10" fill="#F5E9A8" opacity=".8"/>'
                               for c in range(int((w - 14) // 15)) for r in range(int((h - 14) // 20)) if rng.random() < .4)
            x += w + rng.random() * 8
    shine = "".join(f'<rect x="{rng.random() * 1160:.0f}" y="{660 + rng.random() * 130:.0f}" width="{30 + rng.random() * 90:.0f}" height="4" fill="#fff" opacity=".22"/>' for _ in range(46))
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/><circle cx="880" cy="190" r="56" fill="#FFF8DC" opacity=".9"/>{out}<rect y="640" width="1200" height="160" fill="#456A78"/>{shine}', grad("s", top, low))


def beach(rng, f, a):
    top, low = rng.choice(SKIES[:2] + SKIES[3:])
    def palm(x, y, s):
        leaves = "".join(f'<path d="M0 0 Q{math.cos(r) * 110:.0f} {math.sin(r) * 110 - 50:.0f} {math.cos(r) * 200:.0f} {math.sin(r) * 150 + 34:.0f} Q{math.cos(r) * 90:.0f} {math.sin(r) * 90 - 12:.0f} 0 0Z" fill="#2F6F66"/>' for r in (-2.9, -2.3, -1.6, -.9, -.2, .3, 2.8))
        return f'<g transform="translate({x} {y}) scale({s})"><path d="M-8 0 Q-40 240 20 470 H52 Q0 240 12 0Z" fill="#5C6F6B"/>{leaves}</g>'
    brolly = lambda x, c: f'<g transform="translate({x} 660)"><path d="M0 -130V60" stroke="#fff" stroke-width="8"/><path d="M-110 -96 Q0 -240 110 -96Z" fill="{c}"/><path d="M-36 -96 Q0 -240 36 -96Z" fill="#fff" opacity=".7"/></g>'
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/><circle cx="300" cy="230" r="64" fill="#FFF8DC"/>{cloud(720, 150, 1)}{cloud(480, 260, .6)}<rect y="410" width="1200" height="220" fill="#5E9FA5"/><path d="M0 540 Q300 500 620 548 T1200 530V660H0Z" fill="#8CC5C2"/>'
               f'<path d="M0 596 Q320 550 640 600 T1200 580V800H0Z" fill="#fff"/><path d="M0 612 Q320 566 640 616 T1200 596V800H0Z" fill="#EFEBD3"/>{brolly(420, "#C98E93")}{brolly(690, "#5E948C")}{palm(1010, 270, 1)}{palm(1130, 350, .8)}', grad("s", top, low))


def mountains(rng, f, a):
    top, low = rng.choice(SKIES)
    peaks = "".join(f'<path d="M{x - w} 640 L{x} {y} L{x + w} 640Z" fill="#6B8791"/><path d="M{x} {y} L{x - w * .28:.0f} {y + (640 - y) * .28:.0f} L{x - w * .08:.0f} {y + (640 - y) * .2:.0f} L{x + w * .06:.0f} {y + (640 - y) * .31:.0f} L{x + w * .28:.0f} {y + (640 - y) * .28:.0f}Z" fill="#F7FAF9"/>'
                    for x, y, w in ((260, 230, 340), (900, 190, 400), (590, 300, 300)))
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/>{stars(rng, 1200, 300, 60) if top == "#1E2A44" else cloud(560, 150, .9)}{peaks}{ridge(rng, 1200, 600, 110, 120, "#4F726D")}{ridge(rng, 1200, 690, 90, 60, "#335A54")}', grad("s", top, low))


def harbour(rng, f, a):
    top, low = rng.choice(SKIES)
    colours = ["#8FB3A2", "#E6BCB6", "#8FB3C2", "#E3E5B0", "#C98E93", "#DDEDEA"]
    out, x = "", 0
    while x < 1200:
        w, h = 90 + rng.random() * 50, 200 + rng.random() * 120
        y = 560 - h
        out += f'<path d="M{x:.0f} {y:.0f} L{x + w / 2:.0f} {y - 54:.0f} L{x + w:.0f} {y:.0f}V560H{x:.0f}Z" fill="{rng.choice(colours)}"/>'
        out += "".join(f'<rect x="{x + w * c:.0f}" y="{y + 24 + 54 * r:.0f}" width="18" height="30" fill="{INK}" opacity=".7"/>' for c in (.18, .6) for r in range(int((h - 40) // 54)))
        x += w
    boat = lambda x, y, s, c: f'<g transform="translate({x} {y}) scale({s})"><path d="M-90 0H90L62 40H-62Z" fill="{c}"/><path d="M0 -8V-190" stroke="#fff" stroke-width="7"/><path d="M8 -184 L84 -24H8Z" fill="#fff"/><path d="M-8 -150 L-62 -24H-8Z" fill="#fff" opacity=".8"/></g>'
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/>{cloud(300, 120, .9)}{cloud(900, 90, .7)}{out}<rect y="556" width="1200" height="20" fill="#7E9093"/><rect y="576" width="1200" height="224" fill="#456A78"/>{boat(330, 650, 1, "#2F3E4C")}{boat(840, 690, 1.2, "#335A54")}', grad("s", top, low))


def aurora(rng, f, a):
    bands = ""
    for n, c in enumerate(("#8CE0C0", "#8CBDB5", "#D9A7C7")):
        y = 170 + n * 70
        d = f"M-50 {y} " + " ".join(f"Q{x + 75} {y + rng.randint(-110, 110)} {x + 150} {y + rng.randint(-50, 50)}" for x in range(-50, 1250, 150))
        bands += f'<path d="{d}" stroke="{c}" stroke-width="{90 - n * 16}" fill="none" opacity=".5" filter="url(#f)"/>'
    return svg(1200, 800, f'<rect width="1200" height="800" fill="url(#s)"/>{stars(rng, 1200, 560, 150)}{bands}{ridge(rng, 1200, 640, 170, 170, "#33485A")}{ridge(rng, 1200, 730, 70, 90, "#E3ECE8")}'
               '<g transform="translate(560 640)"><path d="M0 40 L70 -30 L140 40V110H0Z" fill="#7A2E43"/><path d="M-12 44 L70 -40 L152 44" stroke="#fff" stroke-width="14" fill="none"/><rect x="50" y="42" width="40" height="38" fill="#F5D76E"/></g>',
               grad("s", "#101B2E", "#2F4A5C") + '<filter id="f" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="26"/></filter>')


def draw(kind, rng, flight, airports):
    return globals()[kind](rng, flight, airports)
