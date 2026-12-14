"""Generate three separate libraries with the same physical interface as the starter kit."""
from pathlib import Path
D=Path(__file__).resolve().parent
base=(D/'make_modules.py').read_text(encoding='utf8')
exec(base.split('\ncore()\n')[0],globals())
exec('def setup('+base.split('\ndef setup(',1)[1].split('\ndef clone(',1)[0],globals())
b.data.scenes.remove(gallery)
titles=['01  |  Structure','02  |  Sensing','03  |  Energy']
groups=['structure','sensors','energy']
captions=[['КАРКАС','ПАНЕЛЬ','БРОНЯ','ЭЛАСТИЧНАЯ СЕКЦИЯ','ДВИГАТЕЛЬ','АМОРТИЗАТОР','ТРОС','ЗАХВАТ','КОЛЕСО'],
['ДАТЧИК ДАВЛЕНИЯ','ДАТЧИК ПОЛОЖЕНИЯ','АКСЕЛЕРОМЕТР','КАМЕРА','МИКРОФОН','ДАТЧИК ТЕМПЕРАТУРЫ','ПОИСК РЕСУРСОВ','ДИАГНОСТИКА','ПАМЯТЬ'],
['СОЛНЕЧНАЯ ПАНЕЛЬ','ГЕНЕРАТОР','РЕКУПЕРАТОР','РАДИАТОР','МОДУЛЬ ПИТАНИЯ','ЭНЕРГОПРОВОД','РЕМОНТ','РАЗМНОЖЕНИЕ','ХРАНИЛИЩЕ','ПЕРЕРАБОТЧИК','КОММУНИКАТОР','ПЕРЕСТРОЙКА']]
font_path=Path('C:/Windows/Fonts/calibrib.ttf')
f=b.data.fonts.load(str(font_path)) if font_path.exists() else b.data.fonts[0]
expected=list(json.loads((D.parent/'engine'/'logic'/'parts.json').read_text(encoding='utf8')))[14:]
for idx,name in enumerate(groups):
    gallery=s if not idx else b.data.scenes.new(titles[idx])
    gallery.name=titles[idx];b.context.window.scene=gallery
    catalog={}
    offset=[0,9,18][idx]
    exec(compile((D/('extra_'+name+'.py')).read_text(encoding='utf8'),name+'.py','exec'),globals())
    keys=list(catalog)
    print(name,keys)
    assert keys==expected[offset:offset+len(captions[idx])]
    wide=idx==2
    setup(gallery,2100 if wide else 1776,1632)
    studio(gallery,(0,-2.2,5.7),(0,0,.03),1.48 if wide else 1.145)
    for i,key in enumerate(keys):
        nx=4 if wide else 3
        x=(i%nx-(nx-1)*.5)*350;y=(1-i//nx)*366
        o,cl=catalog[key]
        basis=spin(-67)@rx(-90)@spin(85) if o.get('side_view') else spin(-25)@rx(-32)
        if key in ['Solar','Panel','Armor','Wheel']:basis=spin(-25)@rx(-16)
        if key in ['Camera','Thermal','Generator','Resource']:basis=spin(30)@rx(-28)
        o.matrix_basis=basis
        pts=[coords(ob)@v.co for ob in cl.objects if ob.type=='MESH' for v in ob.data.vertices]
        center=[500*(min(p[k] for p in pts)+max(p[k] for p in pts)) for k in range(2)]
        o.matrix_basis=T(x-center[0],y+12-center[1],-1000*min(p.z for p in pts))@basis
        stamp(None,T(x-137,y-143,.3),str(13+offset+i),28,hot,f)
        label=stamp(None,T(x-109,y-143,.3),captions[idx][i],22,ink,f);label.data.align_x='LEFT'
        box(None,T(x,y-164,.1),(301,1.4,.12),line,0)
        box(None,T(x-137,y-164,.24),(27,2.7,.18),hot,0)
    b.context.view_layer.update()
    deps=b.context.evaluated_depsgraph_get()
    for ob in list(C.objects):
        if ob.type=='FONT':
            geom=b.data.meshes.new_from_object(ob.evaluated_get(deps),depsgraph=deps)
            obj(ob.name+'.type',geom,None,ob.matrix_basis)
            b.data.objects.remove(ob,do_unlink=True)
    gallery.render.filepath='//'+name+'.png'
b.data.fonts.remove(f)
b.context.window.scene=s
exec('for screen in '+base.split('for screen in ',1)[1].split('\ns.render.filepath=',1)[0],globals())
b.ops.wm.save_as_mainfile(filepath=str(D/'extension.blend'))
