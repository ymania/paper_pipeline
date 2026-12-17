from html import escape

def report(out,r):
    status={'candidate':'待核准','conflict':'双源或基线冲突','transient':'短时波动','missing':'缺测','stable':'稳定'}
    applied={e['slot'] for e in r['events']}
    page="""<!doctype html><meta charset=utf-8><title>AutoBIM · 04</title>
<style>body{max-width:960px;margin:4% auto;font:17px/1.7 sans-serif;padding:1em}*{color:black}
table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #aaa;text-align:left}th{background:#def}img{width:49%}summary{cursor:pointer}h2{border-left:6px solid #53bca8;padding-left:10px}</style>
<b>AUTOBIM / 04 · 离线推演</b><h1>窗洞变化如何影响整栋采购？</h1>"""
    if r['synthetic']:page+='模拟观测与虚拟报价，不是现场实测或采购建议。'
    page+='<h2>01　观测与核准</h2><table><tr><th>窗位<th>原宽 mm<th>后两期均值 mm<th>处理</tr>'
    for x in r['signals']:
        k=x['slot']
        page+=f"<tr><td>{escape(k)}<td>{x['before']}<td>{x.get('after','—')}<td>{'已更新' if k in applied else status[x['state']]}</tr>"
    page+=f"""</table><p>表中仅列有记录的窗位。更新 {len(applied)} 处，墙体净体积变化 {r['changed_wall_m3']} m³。整栋需求（mm：套）：{r['demand']}</p>
<h2>02　同视角对照</h2>左为原版，右为更新版。点击按钮切换视角。<p>"""
    for i in range(8):
        page+=f"""<button onclick="document.querySelectorAll('img').forEach(x=>x.src=x.dataset.dir+'/view0{i}.png')">{i+1}</button> """
    page+='</p>'+''.join(f'<img data-dir="{d}" src="{d}/view00.png"> ' for d in ['baseline','revised'])
    page+='<h2>03　整栋采购方案</h2>费用含供应商启用费。适配件仅是假设，不改变窗洞尺寸。'
    for key,label in [('exact','原规格'),('options','允许适配'),('late_allowed','30 天情景（允许适配）')]:
        a=r[key]
        if not a:
            page+=f'<p>{label}：无可行方案</p>';continue
        page+=f"<details open><summary>{label} · {a['deadline']} 天 · {a['total']:,} 成本单位</summary>"
        for l in a['lines']:
            page+=f"<div>{escape(l['vendor'])}　洞口 {l['opening']} → 套件 {l['kit']} mm × {l['qty']}　每套适配费 {l['adapter']}</div>"
        page+='</details>'
    page+='<hr><a href="inputs.json">输入</a> / <a href="decision.json">事件链与方案</a> / <a href="revised/scene.json">更新模型</a>'
    (out/'index.html').write_text(page,encoding='utf8')
