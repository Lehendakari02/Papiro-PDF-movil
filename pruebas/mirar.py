"""What is wrong on a screen without anybody looking: buttons with no name for
who cannot see them, smaller than a finger, out of the screen, texts cut or
too small. Every screenshot of every test is looked at with

    PAPIRO_AUDITA=1 bash pruebas/todas.sh CARPETA; grep -h "^AUD" …
"""

from PySide6.QtCore import QPointF, QObject
from PySide6.QtGui import QAccessible

QAccessible.setActive(True)
SEEN=set()
def look(win, where):
    W, H = win.width(), win.height()
    def walk(it, clip):
        if not it.isVisible() or it.opacity()<.05: return
        p=it.mapToScene(QPointF(0,0)); x,y,w,h=p.x(),p.y(),it.width(),it.height()
        box=(max(clip[0],x),max(clip[1],y),min(clip[2],x+w),min(clip[3],y+h)) if it.clip() else clip
        on = w>0 and h>0 and x<box[2]-1 and x+w>box[0]+1 and y<box[3]-1 and y+h>box[1]+1
        names=[c for c in [it.metaObject().className()]]
        mo=it.metaObject(); anc=set(); m=mo
        while m: anc.add(m.className()); m=m.superClass()
        def say(k,extra=""):
            o=it; n=""
            while o is not None and not n: n=o.objectName(); o=o.parentItem()
            key=(k,n,extra)
            if key not in SEEN: SEEN.add(key); print(f"AUD {k} | {where} | {n} | {extra} | {x:.0f},{y:.0f} {w:.0f}x{h:.0f}",flush=True)
        if on and "QQuickAbstractButton" in anc:
            t=str(it.property("text") or "")
            seen = QAccessible.queryAccessibleInterface(it)
            a = seen.text(QAccessible.Text.Name) if seen else ""
            if not t and not a: say("SIN-NOMBRE")
            if min(w,h)<43.5: say("PEQUENO",t or str(a))
            if (x<-1 or x+w>W+1) and not any(True for _ in [] ): say("FUERA",t or str(a))
        if on and "QQuickText" in anc:
            if it.property("truncated"): say("CORTADO",str(it.property("text"))[:60])
            elif it.property("text") and it.property("contentWidth")>w+1.5 and w>0: say("DESBORDA",str(it.property("text"))[:60])
            px=it.property("font").pixelSize()
            if it.property("text") and 0<px<12: say("LETRA",str(px)+" "+str(it.property("text"))[:30])
        for c in it.childItems(): walk(c,box)
    try: walk(win.contentItem(),(0,0,W,H))
    except Exception as e: print("AUD ERROR",repr(e),flush=True)
