"""Draw the two top-view pad studies in mm. Print SVG to stdout."""
print('''<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="536" viewBox="0 0 1020 536">
<title>U1 / D1 study only - component side in mm</title>
<rect width="1020" height="536" fill="#f6f8fa"/>
<g font-family="sans-serif" fill="#142d49" font-size="17">
<text x="25" y="34" font-size="22">P2.6   /   TOP VIEW   ·   mm   /   STUDY ONLY</text>
<text x="25" y="65" fill="#16756f">Teal = copper / paste</text>
<text x="295" y="65" fill="#9b4800">Orange = body span min..max</text>
<text x="655" y="65">Stroke = 0.18 track   ·   clearance ≥ 0.15</text>''')
for col, trial in enumerate((False, True)):
    center = 255+510*col
    print(f'<text x="{center}" y="100" text-anchor="middle" font-weight="bold">',
          'Study · supplier examples' if trial else 'Original · Gerber', '</text>')
    for led, y, scale in [(False, 196, 90), (True, 388, 49)]:
        if led:
            width, height, radius, pitch, step = 1.8, .8, 0, 3.4, 1.5 if trial else 1.8
            sizes = [(3.3, 2.6), (3.7, 3)]
            rows = [-step/2, step/2]
        else:
            width, height, radius, pitch = (.67, .3, .05, 1.48) if trial else (.675, .35, .0875, 1.425)
            sizes = [(1.1, 1.5), (1.3, 1.7)]
            rows = [-.5, 0, .5]
        print(f'<g transform="translate({center} {y}) scale({scale})">')
        for x in (-pitch/2, pitch/2):
            for pos in rows:
                print(f'<rect x="{x-width/2}" y="{pos-height/2}" width="{width}" height="{height}" rx="{radius}" fill="#99ddd6" stroke="#16756f" stroke-width=".012"/>')
        for w, h in sizes:
            print(f'<rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" stroke="#a44c00" stroke-dasharray=".06 .04" stroke-width=".018" fill="none"/>')
        if led:
            for pos in ([0] if trial else [-.2, .2]):
                print(f'<path d="M-1.02 {pos} H1.02" stroke="#142d49" stroke-width=".18"/>')
        print('</g>')
        title = "D1" if led else "U1"
        gap = round(rows[1]-rows[0]-height, 3)
        print(f'<text x="{center}" y="{y+99}" text-anchor="middle">{title}   {width} × {height}   /   gap {gap}   /   R{radius}</text>')
print('''<text x="510" y="522" text-anchor="middle">D1 channel detail only. Paste thickness 0.10 assumed. No assembly tolerance included.</text>
</g></svg>''')
