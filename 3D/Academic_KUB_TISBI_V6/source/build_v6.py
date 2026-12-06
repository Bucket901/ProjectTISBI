import math, sys, json, re
from pathlib import Path
import numpy as np, trimesh
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import ConvexHull
P=Path(__file__).resolve().parent
src=Path(sys.argv[1]) if len(sys.argv)>1 else P/'office_v5.glb'
old=trimesh.load(src,force='scene'); s=trimesh.Scene()
def material(n,rgb,rough=.67,metal=0): return trimesh.visual.material.PBRMaterial(name=n,baseColorFactor=[*rgb,255],roughnessFactor=rough,metallicFactor=metal)
M={k:material(k,c) for k,c in {'oak':(184,148,104),'walnut':(122,83,58),'navy':(32,57,80),'blue':(42,111,159),'cream':(234,220,197),'ivory':(248,242,229),'sage':(125,153,125),'terracotta':(189,112,79),'ink':(34,41,48),'paper':(251,245,226),'leaf':(60,112,72),'pot':(180,116,83),'gold':(189,151,79),'fabric':(74,119,139),'pale':(149,177,175),'rug':(157,173,173),'floor':(218,206,184),'rubber':(51,57,62),'screen':(36,79,107)}.items()}
def add(n,m,mat,loc=(0,0,0),parent=None):
 m.visual=trimesh.visual.TextureVisuals(material=mat)
 s.add_geometry(m,geom_name=n,node_name=n,parent_node_name=parent,transform=trimesh.transformations.translation_matrix(loc))
def box(n,c,d,m): add(n,trimesh.creation.box(extents=d),m,c)
def rounded_mesh(d,r):
 d=np.asarray(d); r=min(r,min(d)*.44); a=d/2-r
 u=trimesh.creation.icosphere(subdivisions=1).vertices*r
 pts=np.concatenate([u+a*np.array([i,j,k]) for i in [-1,1] for j in [-1,1] for k in [-1,1]])
 return trimesh.convex.convex_hull(pts)
def roundbox(n,c,d,m,r=.055): add(n,rounded_mesh(d,r),m,c)
def rod(n,a,b,r,m):
 a,b=np.array(a),np.array(b); v=b-a; t=trimesh.creation.cylinder(radius=r,height=np.linalg.norm(v),sections=12); t.apply_transform(trimesh.geometry.align_vectors([0,0,1],v)); add(n,t,m,(a+b)/2)
def ball(n,c,d,m):
 t=trimesh.creation.icosphere(subdivisions=1); t.apply_scale(d); add(n,t,m,c)
def plane(n,c,w,h,img,normal='front'):
 x,y,z=c
 v=np.array([[x-w/2,y,z-h/2],[x+w/2,y,z-h/2],[x+w/2,y,z+h/2],[x-w/2,y,z+h/2]])
 t=trimesh.Trimesh(vertices=v,faces=[[0,1,2],[0,2,3]],process=False)
 mat=trimesh.visual.material.PBRMaterial(name=n+'_texture',baseColorTexture=img,roughnessFactor=.85,doubleSided=True)
 t.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=mat)
 s.add_geometry(t,geom_name=n,node_name=n)
def label(n,c,w,h,title,sub=None,background=(33,57,78)):
 img=Image.new('RGB',(768,200),background); d=ImageDraw.Draw(img); f='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; f2='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
 d.rectangle((0,0,13,199),fill=(100,190,205)); sz=58
 while d.textlength(title,font=ImageFont.truetype(f,sz))>700: sz-=2
 d.text((33,37 if sub else 64),title,font=ImageFont.truetype(f,sz),fill=(250,246,235));
 if sub: d.text((35,117),sub,font=ImageFont.truetype(f2,29),fill=(173,206,213))
 plane(n,c,w,h,img)
# Keep existing parts, but remove obstructions, broken fronts, and flat lounge. Agents are rebuilt as grouped smaller models.
roles={'Coordinator':(-7.35,-3.2,0),'Methodist':(-7.15,2.10,.56),'Planner':(-2.35,2.10,.56),'Curator':(2.35,2.15,.56),'Reviewer':(7.05,2.10,.56)}
newroles={'Coordinator':(-7.15,-2.75,.09),'Methodist':(-6.7,2.15,.56),'Planner':(-1.6,2.20,.56),'Curator':(2.15,1.94,.56),'Reviewer':(6.8,1.94,.56)}
for n in sorted(old.graph.nodes_geometry):
 if n.startswith(('WP_','Rear_Window_','Room_Light_','Room_Divider_','Lounge_','Reception_','Student_Locker_','Collaboration_Pinboard','Collab_Sticky_','Stair_','Lobby_Stair_','Platform_Fascia_','Left_Side_Wall_Lobby','Right_Side_Wall_Lobby','TISBI_Logo','Front_Baseboard','Main_Lobby_Floor','Rear_Office_Platform')): continue
 if any(k in n for k in ('_FrontGlass','_FrontFrame','_FrontHeader','_GlassDoor','_DoorHandle','_Nameplate')): continue
 T,g=old.graph[n]; T=T.copy(); mesh=old.geometry[g].copy(); mat=mesh.visual.material
 if n.startswith('Agent_'):
  role=n.split('_')[1]; origin=np.array(roles[role]); dest=np.array(newroles[role]); scale=.69
  root='Agent_'+role
  if root not in s.graph.nodes: s.graph.update(frame_to=root,frame_from=s.graph.base_frame,matrix=trimesh.transformations.translation_matrix(dest))
  mesh.apply_transform(T); mesh.apply_translation(-origin); mesh.apply_scale(scale)
  # Local parts can rotate later under their common agent root.
  s.add_geometry(mesh,geom_name=n,node_name=n,parent_node_name=root,transform=np.eye(4)); continue
 # soften selected furniture box edges; retain original dimensions/material
 if len(mesh.faces)==12 and any(k in n for k in ('_Top','_Chair_Back','_DrawerUnit','_Table','_Cabinet','_Sideboard')):
  mesh=rounded_mesh(mesh.extents,.035); mesh.visual=trimesh.visual.TextureVisuals(material=mat)
 # chairs at rear-facing side have back in front of tabletop; rotate them around center where appropriate
 if n=='Rear_Back_Wall':
  mesh=trimesh.creation.box(extents=(18.9,.2,2.85)); mesh.visual=trimesh.visual.TextureVisuals(material=mat); T[:3,3]=(0,5.82,1.985)
 s.add_geometry(mesh,geom_name=n,node_name=n,transform=T)
# Plank floor: low geometry, visible rhythm, with a full usable corridor.
box('Lobby_Floor',(0,-2.34,.02),(18.9,7.8,.14),M['floor'])
box('Rear_Platform',(0,3.55,.46),(18.9,4.55,.20),M['oak'])
for i in range(23):
 x=-9.2+i*.82
 box('Oak_Plank_Seam_%02d'%i,(x,3.55,.561),(.013,4.5,.003),M['walnut'])
for x in [-5.45,5.45]: box('Platform_Fascia_'+str(x),(x,1.24,.29),(8.0,.13,.55),M['cream'])
# Wide stair treads span entire height, corridor starts at rear edge.
for i in range(3):
 y=.01+i*.43; top=.245+i*.1575
 roundbox('Step_%d'%i,(0,y,top/2+.04),(3.0,.46,top),M['oak'],.022)
for x in [-1.6,1.6]:
 rod('StairRail_'+str(x),(x,-.2,.72),(x,1.15,1.18),.027,M['ink'])
 for y in [-.16,.55,1.15]: rod('StairPost_%s_%s'%(x,y),(x,y,.13+max(y,0)*.38),(x,y,.72+max(y,0)*.4),.025,M['ink'])
# Side dividers now begin behind the unobstructed shared walkway (y 1.35–2.55).
for i,x in enumerate([-4.7,0,4.7]):
 color=[M['sage'],M['terracotta'],M['navy']][i]
 box('Divider_%d'%i,(x,4.14,1.62),(.15,3.17,2.12),color)
 box('Divider_Cap_%d'%i,(x,4.14,2.7),(.18,3.2,.045),M['oak'])
# open front: no glass fence. Narrow decorative frame on far right only.
for y in [3.0,4.25,5.5]: box('SideFrame_'+str(y),(9.35,y,1.85),(.055,.055,2.58),M['ink'])
box('SideFrameTop',(9.35,4.25,3.15),(.055,2.55,.06),M['ink'])
# Reception rebuilt behind desk, with sign facing the open side.
roundbox('Reception_BrandWall',(-7.2,-1.95,1.53),(3.55,.22,2.9),M['navy'],.025)
# use embedded exact user logo from V5, now in the correct orientation
logo=old.geometry[old.graph['TISBI_Logo_Plaque'][1]].visual.material.baseColorTexture
plane('TISBI_Logo_Plaque',(-7.2,-2.07,2.04),1.37,1.37,logo.convert('RGB'))
label('Reception_Welcome',(-7.2,-2.074,1.14),2.8,.36,'АКАДЕМИЧЕСКИЙ КУБ',background=(32,57,80))
roundbox('Reception_Counter',(-7.1,-4.13,.65),(2.95,.94,1.12),M['walnut'],.13)
roundbox('Reception_Top',(-7.1,-4.13,1.24),(3.08,1.06,.13),M['ivory'],.055)
for i in range(21):
 x=-8.46+i*.135
 roundbox('Reception_OakSlat_%02d'%i,(x,-4.611,.64),(.065,.06,.94),M['oak'],.018)
label('Reception_DeskSign',(-7.1,-4.65,.76),1.60,.39,'РЕСЕПШЕН')
roundbox('Reception_Monitor',(-6.58,-4.0,1.53),(.62,.10,.40),M['ink'],.035)
box('Reception_MonitorFoot',(-6.58,-4.0,1.32),(.30,.23,.06),M['ink'])
box('Reception_Keyboard',(-6.58,-4.27,1.325),(.50,.17,.028),M['ink'])
# Room signs integrated into the exported GLB, no Blender-only text placement.
for x,ru,en in [(-7.05,'МЕТОДИЧЕСКИЙ','METHOD ROOM'),(-2.35,'ДИСПЕТЧЕРСКАЯ','SCHEDULE ROOM'),(2.35,'КУРАТОРСКАЯ','CURATOR ROOM'),(7.05,'ПЕРЕГОВОРНАЯ','MEETING ROOM')]:
 label('RoomSign_'+en.replace(' ','_'),(x,5.45,3.19),3.55,.63,ru,en)
# Books, mugs, laptops, document stacks. Furniture legs for formerly floating tables.
for j,(x,y,z,w,d) in enumerate([(2.25,3.45,1.52,2.35,1.15),(7,3.55,1.52,3,1.38)]):
 for sx in [-1,1]:
  for sy in [-1,1]: box('MeetingTableLeg_%d_%d_%d'%(j,sx,sy),(x+sx*(w/2-.17),y+sy*(d/2-.15),1.02),(.10,.10,.86),M['ink'])
 for k in range(3):
  roundbox('Meeting_Notebook_%d_%d'%(j,k),(x-.65+k*.62,y-.17,z+.10),(.30,.39,.045),[M['navy'],M['terracotta'],M['sage']][k],.015)
# Give lower floor a social focal point: rounded sofa, armchairs and accessible circulation.
roundbox('Lounge_Rug',(5.55,-3.75,.10),(5.6,3.35,.035),M['rug'],.012)
roundbox('Sofa_Base',(5.45,-2.84,.41),(3.3,.95,.53),M['fabric'],.12)
roundbox('Sofa_Back',(5.45,-2.43,.82),(3.3,.26,.84),M['fabric'],.10)
for k in range(3):
 x=4.4+k*1.05
 roundbox('Sofa_Seat_%d'%k,(x,-2.97,.70),(.97,.73,.20),M['pale'],.075)
 roundbox('Sofa_BackCushion_%d'%k,(x,-2.59,.96),(.96,.22,.52),M['pale'],.09)
for x in [3.85,7.05]: roundbox('Sofa_Arm_'+str(x),(x,-2.85,.71),(.24,.96,.55),M['fabric'],.09)
for x in [3.7,7.35]:
 roundbox('Armchair_Base_'+str(x),(x,-4.85,.42),(.86,.85,.54),M['navy'],.1)
 roundbox('Armchair_Back_'+str(x),(x,-5.18,.84),(.86,.24,.70),M['navy'],.09)
 roundbox('Armchair_Seat_'+str(x),(x,-4.77,.70),(.72,.62,.18),M['pale'],.07)
roundbox('CoffeeTable',(5.45,-4.22,.53),(1.70,.90,.12),M['oak'],.06)
for x in [4.80,6.10]:
 for y in [-4.52,-3.92]: rod('CoffeeLeg_%s_%s'%(x,y),(x,y,.12),(x,y,.49),.043,M['ink'])
roundbox('CoffeeTable_Magazine',(5.18,-4.17,.61),(.34,.46,.035),M['blue'],.009)
roundbox('CoffeeTable_Book',(5.69,-4.31,.62),(.27,.36,.06),M['cream'],.012)
# Coffee / print station by central aisle instead of blocking it.
roundbox('CoffeeStation',(-4.55,-.35,.62),(1.55,.68,1.05),M['walnut'],.045)
roundbox('CoffeeStationTop',(-4.55,-.35,1.18),(1.62,.73,.09),M['cream'],.035)
roundbox('CoffeeMachine',(-4.73,-.30,1.43),(.45,.43,.43),M['ink'],.06)
box('CoffeeMachinePanel',(-4.73,-.525,1.47),(.31,.025,.18),M['pale'])
# Desk accessories; tiny but readable colored details.
for j,(x,y,z) in enumerate([(-7.85,3.1,.56),(-5.95,3.1,.56),(-2.25,3.25,.56),(-3.1,-3.55,0),(-.2,-3.55,0)]):
 for k in range(2): roundbox('DeskDocs_%d_%d'%(j,k),(x+.43,y+.13,z+1.013+k*.04),(.26,.32,.035),[M['paper'],M['sage']][k],.008)
 rod('DeskLampStem_%d'%j,(x-.55,y+.20,z+1.02),(x-.55,y+.20,z+1.36),.018,M['ink'])
 ball('DeskLampShade_%d'%j,(x-.55,y+.20,z+1.36),(.13,.13,.085),M['gold'])
# Empty functional nodes (not red geometry). Coordinates are Blender Z-up here.
wp={'Reception':(-6.0,-3.15,.09),'MethodRoom':(-7.05,1.93,.56),'ScheduleRoom':(-2.35,1.93,.56),'CuratorRoom':(2.35,1.93,.56),'MeetingRoom':(7.05,1.93,.56),'StairBottom':(0,-.65,.09),'StairTop':(0,1.75,.56)}
for n,p in wp.items():
 s.graph.update(frame_to='WP_'+n,frame_from=s.graph.base_frame,matrix=trimesh.transformations.translation_matrix(p))
 if n not in ['StairBottom','StairTop']: s.graph.update(frame_to=n,frame_from=s.graph.base_frame,matrix=trimesh.transformations.translation_matrix(p))
# Geometry for a real Z-up preview, then rotate the glTF to its standard Y-up convention.
if '--noexport' not in sys.argv:
 export=s.copy(); export.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0])); (P/'office.glb').write_bytes(trimesh.exchange.gltf.export_glb(export,include_normals=True))
 print('nodes',len(s.graph.nodes),'triangles',sum(len(s.geometry[s.graph[n][1]].faces) for n in s.graph.nodes_geometry),'bytes',(P/'office.glb').stat().st_size)
