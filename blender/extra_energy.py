"""Twelve F60 energy and service modules. Local axis +Z, dimensions in mm."""
def add_energy_set():
    # Helpers only describe each manufactured part. Runtime behaviour is external.
    def base(pa,z=33,wide=36):
        cyl(pa,T(z=17),27,13,dark,1.35,36,29,'Socket neck')
        cyl(pa,T(z=22),29,6,orange,.65)
        cyl(pa,T(z=(24+z)*.5),29,z-24,steel,.6,40,wide,'Flare')
    def duct(pa,F,start,end,rad,coat,name):
        a,bp=V(start),V(end)
        arm=bp-a
        q=arm.to_track_quat('Z','Y').to_matrix().to_4x4()
        return cyl(pa,F@T(*((a+bp)*.5))@q,rad,arm.length,coat,.3,16,name=name)
    def signal(pa,frame,name,usage):
        g=node(name,pa,frame)
        g['service_anchor']=usage
        g['axis_direction']='+Z'
        return g
    # Thin-folding photovoltaic tiles. Their hinge rails attach to the central bridge.
    p=begin('Solar')
    base(p,36,33)
    box(p,T(z=40),(36,116,14),dark,5,'Panel backbone')
    box(p,T(z=47),(15,111,11),iv,3,'Folding latch')
    for side in (-1,1):
        x=side*48
        box(p,T(x,0,42),(79,113,7),alu,2.2,'Panel carrier')
        box(p,T(x,0,45.5),(75,109,4),black,1.8,'Silicone bed')
        for col0 in range(4):
            u=x+17.6*(col0-1.5)
            for row0 in range(5):
                box(p,T(u,(row0-2)*20.8,48),(16.55,19.55,1.7),lens,.71,'PV cell')
            box(p,T(u,0,48.91),(.55,103,.28),steel,.09,'Bus ribbon')
        for j in (-1,1):
            box(p,T(x,j*54.1,47.4),(76,2.4,2.8),orange,.55,'Tip seal')
            bolt(p,T(5*side,j*48,52.6),1.6)
        cyl(p,T(side*9.5,0,47.5)@rx(90),3.2,99,steel,.35,20,name='Wing pin')
        for j in (-41,0,41):
            cyl(p,T(side*9.5,j,47.5)@rx(90),4.5,13,orange,.7,20,name='Hinge sleeve')
    box(p,T(z=52.45),(9,24,2),dark,.8,'Power status')
    box(p,T(z=53.55),(3.8,14,1),light,.22,'Sun indicator')
    signal(p,T(z=49),'Panel normal','irradiance')
    # Guarded axial turbine, with radial stay arms behind the disc of the rotor.
    p=begin('Generator')
    base(p,38,27)
    cyl(p,T(z=44),25,20,dark,3)
    for a in range(0,360,90):
        f=spin(a)
        box(p,f@T(47,0,40),(58,8,11),steel,2,'Stator stay')
        box(p,f@T(68,0,39),(17,14,14),black,2,'Stay mount')
    ring(p,T(z=50),77,70,33,dark,.95,64)
    ring(p,T(z=50),79,76,23,iv,.8,64)
    ring(p,T(z=65.5),78,69,5,orange,.7,64)
    ring(p,T(z=68),73,70,2,steel,.4,64)
    rotor=signal(p,T(z=56),'Turbine spindle','axial_flow')
    cyl(rotor,I,20,19,steel,2)
    for i in range(9):
        # Cambered wedge swept clockwise. All blades clear the throat by > 2 mm.
        verts=[]
        for dz in (-1.45,1.45):
            verts.extend([(15,-4,3+dz),(48,-11,6+dz),(66,-10,6+dz),(64,10,-6+dz),(47,7,-5+dz),(15,4,-3+dz)])
        faces=[tuple(reversed(range(6))),tuple(range(6,12))]+[(j,(j+1)%6,(j+1)%6+6,j+6) for j in range(6)]
        mesh('Impeller blade',rotor,spin(i*40),verts,faces,alu,.8)
    cyl(rotor,T(z=11),20,13,iv,1,48,9,'Hub cone')
    cyl(rotor,T(z=18),9,4,orange,1)
    cyl(rotor,T(z=20),4,2,black,.3,6)
    torx(p,T(z=68),8,75.5,1.3)
    # A tubular recuperative generator with separately modelled stator stacks.
    p=begin('Regen')
    p['side_view']=True
    length=154
    p['length_mm']=length
    port(p,T(z=length))
    cyl(p,T(z=77),24,127,steel,2)
    for f in (I,T(z=length)@rx(180)):
        cyl(p,f@T(z=19),31,12,black,1.8)
        cyl(p,f@T(z=31),44,17,iv,3)
        cyl(p,f@T(z=43),46,10,dark,1)
        ring(p,f@T(z=40),46.5,42,5,orange,.4)
        for a in range(0,360,60):
            box(p,f@spin(a)@T(42,0,31),(6,13,11),steel,1.8,'Lock lug')
    for a in range(0,360,45):
        f=spin(a)
        box(p,f@T(30,0,77),(15,20,64),dark,2,'Stator yoke')
        for j in range(8):
            box(p,f@T(33,0,52.5+7*j),(13,19,5.2),gold,1.65,'Copper winding')
    ring(p,T(z=77),42,30,9,black,.8)
    ring(p,T(z=77),43,41,4,steel,.5)
    for deg in (22.5,112.5,202.5,292.5):
        cyl(p,spin(deg)@T(42,0,77),3.25,78,alu,.55,16,name='Stay bolt')
    # Fin pack on a wide cold plate with exposed supply and return manifolds.
    p=begin('Radiator')
    base(p,34,40)
    box(p,T(z=39),(134,103,14),dark,7,'Cold plate')
    box(p,T(z=45),(127,102,7),steel,2,'Heat spreader')
    for side in (-1,1):
        box(p,T(side*63,0,64),(11,108,51),iv,4,'End frame')
        box(p,T(side*63,0,85),(12,108,9),orange,2.6,'Lift tab')
        for j in (-1,1):
            bolt(p,T(side*63,j*43,89.6),2.5)
            tube(p,[(side*62,30*j,55),(side*76,30*j,55),(side*77,30*j,76),(side*61,30*j,77)],3.9,gold,'Coolant bend')
    for i in range(16):
        x=(i-7.5)*7.3
        box(p,T(x,0,68),(2.9,99,44),alu if i%2 else steel,.7,'Cooling fin')
    for side in (-1,1):
        cyl(p,T(0,side*30,77)@tr(90),4.0,126,gold,.4,16,name='Through pipe')
        box(p,T(0,side*49,56),(123,4,16),dark,1.5,'Fin clamp')
    signal(p,T(z=91),'Exhaust normal','heat_exchange')
    # Flush circular receiver. Its charged lands are distinct from the F60 connector.
    p=begin('Intake')
    base(p,43,53)
    cyl(p,T(z=47),57,14,dark,3,56)
    ring(p,T(z=53),57,43,10,iv,2,56)
    ring(p,T(z=58),52,49,4,orange,.7,56)
    cyl(p,T(z=56),44,9,black,1.5,56)
    for r0 in (14,25,36):
        ring(p,T(z=60.7),r0,r0-5,3,gold,.55,56)
    for a in (0,90,180,270):
        box(p,spin(a)@T(26,0,61.4),(33,5,3),black,.9,'Separator')
        box(p,spin(a)@T(43.5,0,61.9),(7,9,3),rubber,1.3,'Landing pad')
    torx(p,T(z=58.2),8,46,1.6)
    cyl(p,T(z=61),6,3,light,.55)
    signal(p,T(z=63.4),'Dock face','external_power_contact')
    # Flexible high-current trunk. Terminal buses share the F60 datum axis.
    p=begin('PowerLink')
    p['side_view']=True
    length=211
    p['length_mm']=length
    port(p,T(z=length))
    for f in (I,T(z=length)@rx(180)):
        cyl(p,f@T(z=22),28,21,iv,2.2,36,23)
        cyl(p,f@T(z=32),23,10,orange,1)
        cyl(p,f@T(z=40),20,13,black,1,36,17)
        for i in range(3):
            cyl(p,f@T(z=38+4*i),21-i,1.9,steel,.38,28)
    for dx,dy,r0,coat0 in [(-7,0,6.7,dark),(6.8,0,6.5,black),(0,-10,4.5,orange),(0,10,4.5,orange)]:
        tube(p,[(dx,dy,43),(dx,dy+17,68),(dx,dy+23,87),(dx,dy-22,128),(dx,dy-17,144),(dx,dy,168)],r0,coat0,'Flexible bus')
    for side in (-1,1):
        cyl(p,T(0,side*23,105.5-side*20),16,7,black,1,28,name='Keeper')
        cyl(p,T(0,side*23,105.5-side*20),16.6,3,alu,.5,28,name='Clamp')
    # A pair of spring-loaded service jaws around the central repair head.
    p=begin('Repair')
    p['side_view']=True
    base(p,37,32)
    box(p,T(z=51),(52,75,40),iv,8,'Repair cartridge')
    box(p,T(z=65),(53,76,12),orange,3,'Insulated collar')
    cyl(p,T(z=91),16,55,dark,1,36,12,'Service probe')
    cyl(p,T(z=117),13,13,alu,1,32,9)
    cyl(p,T(z=126),7,12,gold,.7)
    for side in (-1,1):
        f=T(0,side*31,72)
        cyl(p,f@tr(90),15,44,dark,1)
        for j in (-1,1):
            cap=f@tr(90*j)
            cyl(p,cap@T(z=23),11,5,steel,.9,24)
            cyl(p,cap@T(z=26),6,3,black,.45,6)
        box(p,f@rx(-side*13)@T(z=33),(20,18,74),steel,3,'Clamp jaw')
        box(p,f@rx(-side*13)@T(0,side*8,35),(21,4,44),orange,1,'Outer guard')
        tip=T(0,side*46,137)@rx(side*37)
        box(p,tip@T(z=19),(20,16,47),dark,3,'Jaw angle')
        box(p,tip@T(0,-side*7,37),(18,7,17),rubber,1.6,'Soft face')
        tube(p,[(0,side*14,34),(0,side*43,51),(0,side*44,70)],3.7,black,'Return line')
    for j in (-1,1):vent(p,T(j*26,0,47)@tr(j*90),4,5,27)
    signal(p,T(z=146),'Repair center','service_contact')
    # Open cradle: a socket for a future seed, no permanently modelled offspring.
    p=begin('Nursery')
    base(p,42,57)
    cyl(p,T(z=45),63,14,dark,2)
    cyl(p,T(z=52),58,10,iv,2)
    cyl(p,T(z=58),49,10,rubber,2)
    ring(p,T(z=63),42,38,2.3,light,.5)
    cyl(p,T(z=63),28,4,black,.8)
    for i in range(6):
        f=spin(60*i)
        box(p,f@T(18,0,66),(10,5,2.5),gold,.4,'Seed contact')
        cyl(p,f@T(58,0,54)@rx(90),12,32,steel,1,28)
        for j in (-1,1):
            cyl(p,f@T(58,17*j,54)@rx(90),8,4,dark,1,20)
        petal=f@T(58,0,54)@tr(13)
        box(p,petal@T(z=31),(17,38,67),iv,5,'Cradle finger')
        box(p,petal@T(-8,0,33),(9,32,54),rubber,3,'Cushion')
        box(p,petal@T(z=63),(18,38,9),orange,3,'Cradle lip')
        box(p,petal@T(8,0,32),(3,8,39),steel,1,'Finger spine')
        bolt(p,petal@T(0,0,67),2.2)
    signal(p,T(z=68),'Seed seat','offspring_origin')
    # Cylindrical removable cartridges share a recessed hexagonal carrier.
    p=begin('Storage')
    base(p,41,54)
    cyl(p,T(z=43),70,12,dark,2.2,6)
    cyl(p,T(z=51),70,7,orange,1.35,6)
    for j in range(6):
        f=spin(60*j)
        # Long external rails and a visible metallic sleeve on every cartridge.
        box(p,f@T(63,0,90),(10,16,98),iv,2.2,'Bin column')
        t=f@T(37,0,0)
        cyl(p,t@T(z=87),17,77,steel,2,30,name='Material capsule')
        cyl(p,t@T(z=114),17.7,14,iv,2,30)
        cyl(p,t@T(z=124),15,8,black,1.2,30)
        cyl(p,t@T(z=129),13,9,alu,1.2,30)
        cyl(p,t@T(z=134),8,4,dark,.7,6)
        box(p,t@T(z=136),(10,3,1.6),orange,.6,'Capsule latch')
    ring(p,T(z=127),70,51,12,dark,1.4,6)
    ring(p,T(z=133),70,58,7,iv,1.1,6)
    for i in range(6):bolt(p,spin(60*i)@T(63,0,137),2.35)
    cyl(p,T(z=95),17,85,dark,1,24)
    cyl(p,T(z=138),17.6,8,orange,1,24)
    box(p,T(z=142),(21,9,4),steel,1.8,'Handle')
    signal(p,T(z=93),'Mass reference','material_storage')
    # Toothed twin rollers and the receiving hopper are separate editable meshes.
    p=begin('Recycler')
    base(p,35,42)
    box(p,T(z=45),(115,82,28),iv,6,'Sorting housing')
    box(p,T(z=52),(116,83,10),orange,2,'Seal')
    box(p,T(z=61),(104,85,14),black,3,'Hopper bed')
    for j in (-1,1):
        box(p,T(j*55,0,80),(12,98,50),dark,3,'End block')
        box(p,T(0,j*45,78),(104,7,46),steel,1.2,'Liner')
        for k in (-1,1):
            f=T(k*61,j*20,82)@tr(k*90)
            cyl(p,f,17.5,9,iv,1.8,24)
            cyl(p,f@T(z=5),13,5,steel,.7,24)
            cyl(p,f@T(z=8),7.5,4,dark,.55,6)
        shaft=T(0,j*20,82)@tr(90)
        cyl(p,shaft,14,112,black,1,24)
        for k in range(8):
            h=shaft@T(z=(k-3.5)*11+j*2.75)
            cyl(p,h,19.7,5,steel,.7,10,name='Roller disc')
            for a in range(0,360,90):
                box(p,h@spin(a+k*13)@T(19,0,0),(6,7,4.8),alu,1,'Feed tooth')
        lip=T(0,j*45,98)@rx(-j*33)
        box(p,lip@T(z=18),(121,6,40),iv,1.3,'Flared feed wall')
        box(p,lip@T(z=38),(125,8,6),orange,1.45,'Safety lip')
        wall=T(56*j,0,98)@tr(j*20)
        box(p,wall@T(z=15),(7,107,39),iv,2,'Side liner')
        box(p,wall@T(z=34),(9,127,7),orange,1.3,'Corner strip')
    signal(p,T(z=133),'Hopper entry','scrap_intake')
    # Paraboloidal radio reflector with three ribs converging on its feed.
    p=begin('Radio')
    base(p,38,28)
    cyl(p,T(z=55),17,39,dark,1.2)
    cyl(p,T(z=59),20,8,orange,.8)
    nring=48
    radii=[9,20,31,42,53,64,75]
    profile=[(r,73+r*r/230) for r in radii]+[(r,69+r*r/230) for r in reversed(radii)]
    verts=[(r*cos(2*pi*i/nring),r*sin(2*pi*i/nring),h) for r,h in profile for i in range(nring)]
    faces=[]
    for k in range(len(profile)):
        a=k*nring;d=((k+1)%len(profile))*nring
        for i in range(nring):
            j=(i+1)%nring
            faces.append((a+i,d+i,d+j,a+j))
    mesh('Parabolic reflector',p,I,verts,faces,iv,0,range(len(faces)))
    ring(p,T(z=96),77,73,6,orange,.8,56)
    cyl(p,T(z=73),10,10,steel,1,24)
    for deg in (30,150,270):
        f=spin(deg)
        duct(p,f,(68,0,91),(8,0,132),2,steel,'Feed support')
        cyl(p,f@T(68,0,94),5,7,dark,.7,20)
    cyl(p,T(z=131),14,18,dark,1,32,10,'Signal horn')
    cyl(p,T(z=140),11,6,orange,1)
    cyl(p,T(z=145),7,4,light,.6)
    signal(p,T(z=147),'Boresight','radio_link')
    # Independent three-finger alignment jig. The moving tips are work contacts,
    # intentionally distinct from standard sockets on through-modules.
    p=begin('Builder')
    base(p,41,45)
    cyl(p,T(z=44),51,14,dark,2)
    cyl(p,T(z=52),49,10,iv,2)
    ring(p,T(z=58),40,29,7,steel,1)
    cyl(p,T(z=59),25,9,black,1)
    cyl(p,T(z=65),17,7,lens,1.7)
    ring(p,T(z=68),14,12,2,light,.4)
    for i in range(3):
        f=spin(i*120+30)
        shoulder=f@T(42,0,53)
        upper=shoulder@tr(25)
        elbow=upper@T(z=56)
        lower=elbow@tr(-53)
        box(p,upper@T(z=28),(18,28,58),iv,4,'Upper link')
        box(p,upper@T(8,0,27),(5,14,35),steel,1.8,'Heat sink')
        box(p,lower@T(z=33),(15,24,70),dark,3,'Lower link')
        box(p,lower@T(z=39),(18,26,28),orange,2,'Positioner')
        box(p,lower@T(-6,0,65),(13,31,15),rubber,1.5,'Alignment shoe')
        for joint0 in [shoulder,elbow]:
            cyl(p,joint0@rx(90),15,35,black,1.4,32)
            for j in (-1,1):
                pivot=joint0@rx(-j*90)
                cyl(p,pivot@T(z=18),13,6,orange,.7,24)
                cyl(p,pivot@T(z=22),8,4,steel,.5,24)
                cyl(p,pivot@T(z=24),4.5,2,dark,.25,6)
        for j in (-1,1):
            box(p,lower@T(0,j*10,64),(18,6,15),alu,1.4,'Guide rail')
        signal(p,lower@T(-11,0,64),'Alignment tip','assembly_clamp')
    signal(p,T(z=160),'Assembly center','construction_center')


add_energy_set()
