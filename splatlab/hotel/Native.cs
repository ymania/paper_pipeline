using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Autodesk.Revit.UI;
using Autodesk.Revit.UI.Events;
public class Native:IExternalApplication {
 string dir=System.IO.Path.GetDirectoryName(typeof(Native).Assembly.Location);
 string P(string n){return System.IO.Path.Combine(dir,n);}
 string[] Lines(string n){return File.ReadAllLines(P(n));}
 double[] Values(string s,int skip){return s.Split('\t').Skip(skip).Select(x=>double.Parse(x,CultureInfo.InvariantCulture)/.3048).ToArray();}
 void Log(string s){File.AppendAllText(P("audit.txt"),s+Environment.NewLine);}
 void Check(bool ok,string s){if(!ok)throw new InvalidOperationException(s);}
 public Result OnStartup(UIControlledApplication app){app.Idling+=Run;return Result.Succeeded;}
 public Result OnShutdown(UIControlledApplication app){app.Idling-=Run;return Result.Succeeded;}
 BuiltInParameter W=BuiltInParameter.WINDOW_WIDTH,H=BuiltInParameter.WINDOW_HEIGHT,M=BuiltInParameter.ALL_MODEL_MARK,S=BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM;
 double Vol(Wall w){return w.get_Parameter(BuiltInParameter.HOST_VOLUME_COMPUTED).AsDouble();}
 IEnumerable<T> All<T>(Document d) where T:Element{return new FilteredElementCollector(d).OfClass(typeof(T)).Cast<T>();}
 bool Writable(Element e,BuiltInParameter p){var a=e.get_Parameter(p);return a!=null&&!a.IsReadOnly&&a.StorageType==StorageType.Double;}

 double F(string s){return double.Parse(s,CultureInfo.InvariantCulture)/.3048;}
 bool ran;
 void Run(object sender,IdlingEventArgs args){
 if(ran)return;ran=true; try{using(var gate=File.Open(P("claimed.lock"),FileMode.CreateNew,FileAccess.Write,FileShare.None)){} }catch(IOException){return;}
 var ui=(UIApplication)sender;var app=ui.Application;Document d=null;
 try{

 var spec=Lines("plan.tsv").Single().Split('\t');
 double rear=double.Parse(spec[0],CultureInfo.InvariantCulture);
 int flank=int.Parse(spec[1]),rearCount=int.Parse(spec[2]);
 Check(rear>=8&&rear<=30&&flank>=2&&rearCount>=2&&flank<=rear/2.2&&rearCount<=25.2/2.2,"footprint or spacing");
 int added=3*(2*flank+rearCount);
 Log("rear="+rear+" flank="+flank+" rearCount="+rearCount);
 d=app.NewProjectDocument(Lines("template.txt")[0]);
 var fd=app.NewFamilyDocument(Lines("family.tsv")[0]);
 try{
 using(var t=new Transaction(fd,"Column family")){
 t.Start();
 fd.OwnerFamily.FamilyCategory=Category.GetCategory(fd,BuiltInCategory.OST_Columns);
 var fm=fd.FamilyManager;fm.NewType("FH - trial 620");
 var height=fm.AddParameter("FH_Height",GroupTypeId.Geometry,SpecTypeId.Length,false);
 fm.Set(height,6.4/.3048);
 var plane=SketchPlane.Create(fd,Plane.CreateByNormalAndOrigin(XYZ.BasisZ,XYZ.Zero));
 var bounds=new Dictionary<int,FamilyParameter>();
 bounds[0]=height;
 Func<int,FamilyParameter> limit=mm=>{
 if(!bounds.ContainsKey(mm)){
 var par=fm.AddParameter("FH_Offset"+mm,GroupTypeId.Geometry,SpecTypeId.Length,false);
 fm.SetFormula(par,"FH_Height - "+mm+" mm");bounds[mm]=par;}
 return bounds[mm];};
 Func<double,double,double,bool,Extrusion> segment=(width,start,end,round)=>{
 var loop=new CurveArray();double r=width/.6096;
 if(round){for(int i=0;i<2;i++)loop.Append(Arc.Create(XYZ.Zero,r,i*Math.PI,(i+1)*Math.PI,XYZ.BasisX,XYZ.BasisY));}
 else{var pts=new[]{new XYZ(-r,-r,0),new XYZ(r,-r,0),new XYZ(r,r,0),new XYZ(-r,r,0)};
 for(int i=0;i<4;i++)loop.Append(Line.CreateBound(pts[i],pts[(i+1)%4]));}
 var profile=new CurveArrArray();profile.Append(loop);
 var ext=fd.FamilyCreate.NewExtrusion(true,profile,plane,end/.3048);
 ext.StartOffset=start/.3048;
 if(start>5)fm.AssociateElementParameterToFamilyParameter(ext.get_Parameter(BuiltInParameter.EXTRUSION_START_PARAM),limit((int)Math.Round((6.4-start)*1000)));
 if(end>5)fm.AssociateElementParameterToFamilyParameter(ext.get_Parameter(BuiltInParameter.EXTRUSION_END_PARAM),limit((int)Math.Round((6.4-end)*1000)));
 return ext;};
 segment(1.04,0,.22,false);segment(.9,.22,.48,false);segment(.82,.48,.58,true);segment(.72,.58,.68,true);
 var shaft=segment(.62,.68,5.8,true);
 segment(.72,5.8,5.91,true);segment(.82,5.91,6.07,true);segment(.95,6.07,6.22,false);
 var top=segment(1.12,6.22,6.4,false);
 fm.Set(height,6.6/.3048);fd.Regenerate();
 Check(Math.Abs(shaft.EndOffset*.3048-6)<.0001&&Math.Abs(top.EndOffset*.3048-6.6)<.0001,"flex");
 Log("6600 flex PASS");fm.Set(height,6.4/.3048);
 Check(t.Commit()==TransactionStatus.Committed,"family");}
 fd.SaveAs(P("FH-Column.rfa"));
 }catch{fd.Close(false);throw;}
 var family=fd.LoadFamily(d);fd.Close(false);
 double initial=0; using(var tx=new Transaction(d,"Fullerton facade study")){
 tx.Start();
 var lv=All<Level>(d).First(l=>Math.Abs(l.ProjectElevation)<.01);
 var view=View3D.CreateIsometric(d,All<ViewFamilyType>(d).First(x=>x.ViewFamily==ViewFamily.ThreeDimensional).Id);
 view.Name="01 - Fullerton - Assumed scale";view.DisplayStyle=DisplayStyle.Shading;
 view.SetCategoryHidden(new ElementId(BuiltInCategory.OST_Levels),true);
 var dir=new XYZ(-.57,1,-.34).Normalize();
 view.SetOrientation(new ViewOrientation3D(new XYZ(100,-120,50),dir.CrossProduct(XYZ.BasisZ.CrossProduct(dir)).Normalize(),dir));view.SaveOrientation();
 var wt=All<WallType>(d).Where(x=>x.Kind==WallKind.Basic).OrderBy(x=>Math.Abs(x.Width*.3048-.25)).First();
 Func<double,double,XYZ> pt=(x,y)=>new XYZ(x/.3048,y/.3048,0);
 Func<double,double,double,double,double,Wall> create=(a,b,y,h,z)=>{
 var w=Wall.Create(d,Line.CreateBound(pt(a,y),pt(b,y)),wt.Id,lv.Id,h/.3048,z/.3048,false,false);
 WallUtils.DisallowWallJoinAtEnd(w,0);WallUtils.DisallowWallJoinAtEnd(w,1);return w;};
 var wall=create(0,25.2,0,3.9,0);wall.get_Parameter(M).Set("FH-FRONT");
 var fill=All<FillPatternElement>(d).First(x=>x.GetFillPattern().IsSolidFill).Id;
 Action<Element,Color> tint=(e,c)=>{var og=new OverrideGraphicSettings();og.SetSurfaceForegroundPatternId(fill);og.SetSurfaceForegroundPatternColor(c);view.SetElementOverrides(e.Id,og);};
 tint(wall,new Color(225,216,199));
 for(int i=0;i<=7;i++){
 var x=.18+i*24.84/7;
 var pier=create(x-.16,x+.16,-wt.Width*.3048,.16+2.85,.24);
 tint(pier,new Color(245,241,226));}
 foreach(double z in new[]{.08,3.25,3.68})tint(create(-.1,25.3,-wt.Width*.3048-.005,.16,z),new Color(240,233,213));
 var sym=All<FamilySymbol>(d).First(s=>s.Category!=null&&s.Category.Id.Value==(long)BuiltInCategory.OST_Windows&&s.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted&&Writable(s,W)&&Writable(s,H));
 Func<string,double,double,FamilySymbol> make=(name,w,h)=>{
 var type=(FamilySymbol)sym.Duplicate(name);type.get_Parameter(W).Set(w/.3048);type.get_Parameter(H).Set(h/.3048);type.Activate();return type;};
 var lower=make("FH-Lights",.43,1.42);var upper=make("FH-Transom",2.51,.39);d.Regenerate();
 double start=Vol(wall);
 foreach(var line in Lines("groups.tsv")){
 var a=line.Split('\t');
 for(int j=0;j<6;j++){
 double sill=(j==5?2.19:.64)/.3048;
 var win=d.Create.NewFamilyInstance(new XYZ(F(a[1])+(j==5?0:(j-2)*.52/.3048),0,sill),j==5?upper:lower,wall,lv,StructuralType.NonStructural);
 win.get_Parameter(S).Set(sill);win.get_Parameter(M).Set("FH-"+a[0]+"-"+j);
 win.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set((a[2]=="0"?"single view":"3 views track "+a[2])+"; assumed pitch 3.60 m; inferred divisions");}}
 d.Regenerate();Log("cut "+(start-Vol(wall))*.0283168466);Check(start>Vol(wall),"cut");
 var baseLevel=Level.Create(d,-3.05/.3048);baseLevel.Name="FH Eaves";
 var backing=create(0,25.2,-.52,3.02,-3.05);
 backing.get_Parameter(M).Set("FH-RECESS");tint(backing,new Color(236,227,208));
 var recess=make("FH-Recess",1.69,1.2);
 Func<double,double,double,double,CurveArray> rect=(l,r,f,b)=>{
 var corners=new[]{pt(l,f),pt(r,f),pt(r,b),pt(l,b)};
 var loop=new CurveArray();for(int k=0;k<4;k++)loop.Append(Line.CreateBound(corners[k],corners[(k+1)%4]));
 return loop;};

 var rt=All<RoofType>(d).Where(q=>q.GetCompoundStructure()!=null).OrderBy(q=>Math.Abs(q.GetCompoundStructure().GetWidth()*.3048-.15)).First();
 Log("roof type "+rt.Name);
 var plane=d.Create.NewReferencePlane(XYZ.Zero,-XYZ.BasisY,XYZ.BasisZ,view);
 var profile=new CurveArray();
 profile.Append(Line.CreateBound(new XYZ(0,-3.55/.3048,-3.05/.3048),new XYZ(0,-.71/.3048,-.49/.3048)));
 d.Regenerate();
 var roof=d.Create.NewExtrusionRoof(profile,plane,baseLevel,rt,-.16/.3048,25.36/.3048);
 Log("extrusion created "+plane.Normal); tint(roof,new Color(190,66,42));roof.get_Parameter(M).Set("FH-Red-Slope");
 d.Regenerate();
 Log("extents "+roof.get_BoundingBox(null).Min+" "+roof.get_BoundingBox(null).Max);double before=roof.get_Parameter(BuiltInParameter.HOST_VOLUME_COMPUTED).AsDouble();initial=roof.get_Geometry(new Options()).OfType<Solid>().Sum(o=>o.Volume);Log("before "+initial); var ft=All<FloorType>(d).Where(t=>!t.IsFoundationSlab&&t.GetCompoundStructure()!=null).OrderBy(t=>Math.Abs(t.GetCompoundStructure().GetWidth()*.3048-.12)).First();
 var floorLoop=new CurveLoop();foreach(Curve c in rect(-.16,25.36,-3.58,rear+.16))floorLoop.Append(c);
 var deck=Floor.Create(d,new List<CurveLoop>{floorLoop},ft.Id,baseLevel.Id);
 deck.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(-.01/.3048);
 deck.get_Parameter(M).Set("FH-DECK");tint(deck,new Color(159,150,135));
 var panel=All<WallType>(d).Where(t=>t.Kind==WallKind.Basic&&t.Width>0).OrderBy(t=>Math.Abs(t.Width*.3048-.10)).First();
 var seen=new List<double>();
 foreach(var line in Lines("groups.tsv")){
 var a=line.Split('\t');double x=F(a[1])*.3048;
 Check(x>1.04&&x<24.16&&seen.All(q=>Math.Abs(q-x)>2.08),"bay overlap");seen.Add(x);
 foreach(int side in new[]{-1,1}){
 double xx=x+side*(1.03-panel.Width*.3048/2);
 Func<double,double,XYZ> yz=(y,z)=>new XYZ(xx/.3048,y/.3048,z/.3048);
 var pts=new[]{yz(-3.20,-3.06),yz(-.98,-3.06),yz(-.98,-.735),yz(-3.20,-2.736)};
 var lines=new List<Curve>();for(int j=0;j<4;j++)lines.Add(Line.CreateBound(pts[j],pts[(j+1)%4]));
 var cheek=Wall.Create(d,lines,panel.Id,baseLevel.Id,false);
 WallUtils.DisallowWallJoinAtEnd(cheek,0);WallUtils.DisallowWallJoinAtEnd(cheek,1);
 cheek.get_Parameter(M).Set("FH-CHEEK-"+a[0]+"-"+side);tint(cheek,new Color(220,210,189));} var hole=d.Create.NewOpening(baseLevel,lv,rect(x-1.03,x+1.03,-3.20,-.98));
 var win=d.Create.NewFamilyInstance(new XYZ(x/.3048,-.52/.3048,-2.34/.3048),recess,backing,baseLevel,StructuralType.NonStructural);
 win.get_Parameter(S).Set(.71/.3048);win.get_Parameter(M).Set("FH-LOW-"+a[0]);
 win.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("Design study - shared bay axis, not surveyed");}
 d.Regenerate();double loss=before-roof.get_Parameter(BuiltInParameter.HOST_VOLUME_COMPUTED).AsDouble();
 Log("precommit parameter delta (not acceptance) "+loss*.0283168466);
 var symbol=(FamilySymbol)d.GetElement(family.GetFamilySymbolIds().First());
 symbol.Activate();d.Regenerate();
 double slabBottom=deck.get_BoundingBox(null).Min.Z*.3048;
 double ground=slabBottom-6.4;
 var grade=Level.Create(d,ground/.3048);grade.Name="FH Trial Colonnade";
 var foundation=new CurveLoop();foreach(Curve edge in rect(-.7,25.9,-4.3,rear+.7))foundation.Append(edge);
 var terrace=Floor.Create(d,new List<CurveLoop>{foundation},ft.Id,grade.Id);
 terrace.get_Parameter(M).Set("FH-BASE");tint(terrace,new Color(193,185,166));
 for(int i=0;i<=7;i++){
 var column=d.Create.NewFamilyInstance(new XYZ(i*3.6/.3048,-2.83/.3048,0),symbol,grade,StructuralType.NonStructural);
 column.get_Parameter(M).Set("FH-C"+i);
 column.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("DESIGN - assumed spacing and height");
 tint(column,new Color(250,242,213));}
 view.DisplayStyle=DisplayStyle.FlatColors;
 var lobby=Wall.Create(d,Line.CreateBound(pt(0,-.62),pt(25.2,-.62)),wt.Id,grade.Id,6.4/.3048,0,false,false);
 lobby.get_Parameter(M).Set("FH-LOBBY");tint(lobby,new Color(227,212,179));
 foreach(double x in new[]{0.0,25.2}){
 var ret=Wall.Create(d,Line.CreateBound(pt(x,-.62),pt(x,-2.13)),wt.Id,grade.Id,6.4/.3048,0,false,false);
 ret.get_Parameter(M).Set(x==0?"FH-LEFT":"FH-RIGHT");tint(ret,new Color(203,185,156));}
 var tall=make("FH-Arcade",.72,2.56);var fan=make("FH-Clerestory",2.54,1.1);
 var ds=All<FamilySymbol>(d).First(q=>q.Category!=null&&q.Category.Id.Value==(long)BuiltInCategory.OST_Doors&&q.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted&&Writable(q,W)&&Writable(q,H));
 var entry=(FamilySymbol)ds.Duplicate("FH-Entry-1200");entry.get_Parameter(W).Set(1.2/.3048);entry.get_Parameter(H).Set(3.18/.3048);entry.Activate();d.Regenerate();
 double gross=Vol(lobby);
 foreach(var row in Lines("groups.tsv")){
 var fields=row.Split('\t');double axis=F(fields[1]);bool central=fields[0]=="G04";
 for(int j=0;j<4;j++){
 if(central&&j==2)continue;
 bool door=central&&j<2;
 var familyType=door?entry:(j==3?fan:tall);
 var sill=(door?0:(j==3?3.96:.62))/.3048;
 var dx=(j==3?0:(door?(j-.5)*1.41:(j-1)*.91))/.3048;
 var obj=d.Create.NewFamilyInstance(new XYZ(axis+dx,-.62/.3048,grade.ProjectElevation+sill),familyType,lobby,grade,StructuralType.NonStructural);
 if(!door)obj.get_Parameter(S).Set(sill);
 obj.get_Parameter(M).Set("DESIGN-"+fields[0]+"-"+j);
 obj.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("Design infill; not surveyed");
 tint(obj,door?new Color(145,86,44):new Color(98,147,159));}}
 d.Regenerate();Check(Vol(lobby)<gross,"lobby cuts");Log("lobby cut m3 "+(gross-Vol(lobby))*.0283168466);
 for(int i=0;i<2;i++){
 var trim=create(.2,25,-.95,.13,ground+(i==0?3.51:5.6));
 tint(trim,new Color(245,230,192));}
 double thick=ft.GetCompoundStructure().GetWidth()*.3048;
 backing.get_Parameter(BuiltInParameter.WALL_USER_HEIGHT_PARAM).Set((3.06-thick)/.3048);
 backing.get_Parameter(BuiltInParameter.WALL_BASE_OFFSET).Set(-3.06/.3048);
 Func<double,double,double,string,Floor> deckAt=(front,back,z,id)=>{
 var perimeter=new CurveLoop();foreach(Curve edge in rect(-.16,25.36,front,back))perimeter.Append(edge);
 var floor=Floor.Create(d,new List<CurveLoop>{perimeter},ft.Id,lv.Id);
 floor.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(z/.3048);
 floor.get_Parameter(M).Set(id);tint(floor,new Color(178,188,188));return floor;};
 deckAt(-.67,rear+.16,0,"TRIAL-UPPER");
 deckAt(-.16,rear+.16,3.9+thick,"TRIAL-CAP");
 var shellTypes=new[]{make("FH-Side-Tall",1.65,3.1),make("FH-Side-Mid",1.42,1.49),make("FH-Side-High",1.55,2.03)};
 d.Regenerate();
 var datum=new[]{grade,baseLevel,lv};
 var starts=new[]{ground,-3.06,0.0};
 var ends=new[]{slabBottom,-thick,3.9};
 var fronts=new[]{-.62,-.52,0.0};
 for(int tier=0;tier<3;tier++){
 var z=starts[tier];var storey=datum[tier];double y=fronts[tier];
 var corners=new[]{pt(0,y),pt(0,rear),pt(25.2,rear),pt(25.2,y)};
 for(int side=0;side<3;side++){
 string key="TRIAL-"+tier+"-"+side;
 var line=Line.CreateBound(corners[side],corners[side+1]);
 var host=Wall.Create(d,line,wt.Id,storey.Id,(ends[tier]-z)/.3048,z/.3048-storey.ProjectElevation,false,false);
 host.get_Parameter(M).Set(key);tint(host,new Color(226,220,202));
 int bays=side==1?rearCount:flank;
 for(int bay=0;bay<bays;bay++){
 XYZ center=line.Evaluate((bay+.5)/bays,true);
 double sill=new[]{1.05,.68,.78}[tier];
 var opening=d.Create.NewFamilyInstance(new XYZ(center.X,center.Y,(z+sill)/.3048),shellTypes[tier],host,storey,StructuralType.NonStructural);
 opening.get_Parameter(S).Set((z+sill)/.3048-storey.ProjectElevation);
 opening.get_Parameter(M).Set(key+"-"+bay);
 opening.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("DESIGN - assumed footprint and fenestration");
 tint(opening,new Color(120,160,171));}}}
 d.Regenerate();
 foreach(int index in new[]{4,5}){
 var ax=(View3D)d.GetElement(view.Duplicate(ViewDuplicateOption.Duplicate));
 ax.Name=index==4?"04 - Fullerton Rear Study":"05 - Fullerton Cutaway";
 var forward=(index==4?new XYZ(.65,-1,-.43):new XYZ(-.52,1,-.56)).Normalize();
 ax.SetOrientation(new ViewOrientation3D(new XYZ(0,0,0)-forward*220,forward.CrossProduct(XYZ.BasisZ.CrossProduct(forward)).Normalize(),forward));ax.SaveOrientation();
 if(index==5){
 ax.SetSectionBox(new BoundingBoxXYZ{Min=new XYZ(-1,2,ground-.4)/.3048,Max=new XYZ(26,14,5)/.3048});
 ax.SetCategoryHidden(new ElementId(BuiltInCategory.OST_SectionBox),true);}}
 foreach(int j in new[]{2,3}){
 var copy=(View3D)d.GetElement(view.Duplicate(ViewDuplicateOption.Duplicate));
 copy.Name=j==2?"02 - Fullerton Elevation":"03 - Fullerton Entry Study";
 var aim=j==2?XYZ.BasisY:new XYZ(.24,1,-.13).Normalize();
 copy.SetOrientation(new ViewOrientation3D(new XYZ(40,-160,0),aim.CrossProduct(XYZ.BasisZ.CrossProduct(aim)).Normalize(),aim));copy.SaveOrientation();
 if(j==3){
 copy.SetSectionBox(new BoundingBoxXYZ{Min=new XYZ(7.4,-5,ground-.25)/.3048,Max=new XYZ(17.8,.3,slabBottom+.02)/.3048});
 copy.SetCategoryHidden(new ElementId(BuiltInCategory.OST_SectionBox),true);}}
 d.Regenerate();
 var planView=ViewPlan.Create(d,All<ViewFamilyType>(d).First(vt=>vt.ViewFamily==ViewFamily.FloorPlan).Id,lv.Id);
 planView.Name="AB32 - Hotel dimensions";planView.Scale=100;
 var axisWalls=All<Wall>(d).Where(w=>w.get_Parameter(M)!=null&&w.get_Parameter(M).AsString()!=null).ToDictionary(w=>w.get_Parameter(M).AsString());
 Action<string,string,XYZ,XYZ> measure=(a1,a2,p1,p2)=>{
 var references=new ReferenceArray();
 references.Append(new Reference(axisWalls[a1]));references.Append(new Reference(axisWalls[a2]));
 var dim=d.Create.NewDimension(planView,Line.CreateBound(p1,p2),references);
 Check(dim!=null,"dimension");};
 measure("TRIAL-2-0","TRIAL-2-2",pt(0,rear+2),pt(25.2,rear+2));
 measure("FH-FRONT","TRIAL-2-1",pt(28,0),pt(28,rear));
 var chain=new ReferenceArray();
 chain.Append(new Reference(axisWalls["TRIAL-2-0"]));
 var rearWindows=All<FamilyInstance>(d).Where(w=>(w.get_Parameter(M).AsString()??"").StartsWith("TRIAL-2-1-")).OrderBy(w=>((LocationPoint)w.Location).Point.X).ToList();
 Check(rearWindows.Count==rearCount,"window count");
 foreach(var win in rearWindows)chain.Append(win.GetReferences(FamilyInstanceReferenceType.CenterLeftRight).First());
 chain.Append(new Reference(axisWalls["TRIAL-2-2"]));
 d.Create.NewDimension(planView,Line.CreateBound(pt(0,rear+1),pt(25.2,rear+1)),chain);
 var cutBox=new BoundingBoxXYZ();
 var basis=Transform.Identity;
 basis.Origin=new XYZ(12.6,6,0)/.3048;
 basis.BasisX=XYZ.BasisX;basis.BasisY=XYZ.BasisZ;basis.BasisZ=-XYZ.BasisY;
 cutBox.Transform=basis;
 cutBox.Min=new XYZ(-18,ground-3,0)/.3048;
 cutBox.Max=new XYZ(18,7,15)/.3048;
 var section=ViewSection.CreateSection(d,All<ViewFamilyType>(d).First(ti=>ti.ViewFamily==ViewFamily.Section).Id,cutBox);
 section.Name="AB32 - Storeys";section.Scale=100;
 d.Regenerate();
 var storeys=new ReferenceArray();
 foreach(var levelItem in datum)storeys.Append(new Reference(levelItem));
 d.Create.NewDimension(section,Line.CreateBound(new XYZ(-2,6,ground)/.3048,new XYZ(-2,6,0)/.3048),storeys);
 StartingViewSettings.GetStartingViewSettings(d).ViewId=planView.Id;Check(tx.Commit()==TransactionStatus.Committed,"commit");}
 var real=All<ExtrusionRoof>(d).Single().get_Geometry(new Options()).OfType<Solid>().Sum(o=>o.Volume);Log("actual loss "+(initial-real)*.0283168466);Check(initial>real,"cut");Log("warnings "+d.GetWarnings().Count);
 var path=P("Fullerton-Shell.rvt");d.SaveAs(path);d.Close(false);d=null;d=app.OpenDocumentFile(path);
 var pv=All<ViewPlan>(d).Single(v=>v.Name=="AB32 - Hotel dimensions");
 var dims=All<Dimension>(d).Where(dm=>dm.OwnerViewId==pv.Id).ToList();
 foreach(var dm in dims.Where(z1=>z1.NumberOfSegments==0))Log("dimension mm "+dm.Value.Value*304.8);
 foreach(double target in new[]{25.2,rear})Check(dims.Any(dm=>dm.NumberOfSegments==0&&Math.Abs(dm.Value.Value*.3048-target)<.001),"dimension mismatch");
 var chainRead=dims.Single(dm=>dm.NumberOfSegments==rearCount+1);
 int partIndex=0;
 foreach(DimensionSegment seg in chainRead.Segments){
 double expectedPitch=25.2/rearCount*((partIndex==0||partIndex==rearCount)?.5:1);
 Check(Math.Abs(seg.Value.Value*.3048-expectedPitch)<.001,"bay pitch");
 Log("bay mm "+seg.Value.Value*304.8);partIndex++;}
 var cutView=All<ViewSection>(d).Single(v=>v.Name=="AB32 - Storeys");
 var levelsRead=All<Dimension>(d).Single(dm=>dm.OwnerViewId==cutView.Id&&dm.NumberOfSegments==2);
 foreach(DimensionSegment seg in levelsRead.Segments)Log("storey mm "+seg.Value.Value*304.8);
 var img=new ImageExportOptions{FilePath=P("Plan32"),ExportRange=ExportRange.SetOfViews,ZoomType=ZoomFitType.FitToPage,PixelSize=2200,HLRandWFViewsFileType=ImageFileType.PNG};
 img.SetViewsAndSheets(new List<ElementId>{pv.Id,cutView.Id});d.ExportImage(img);
 var all=All<FamilyInstance>(d).Where(x=>x.Category.Id.Value==(long)BuiltInCategory.OST_Windows).ToList();
 Check(all.Count==74+added&&all.Count(x=>x.Host.get_Parameter(M).AsString()=="FH-FRONT")==42&&all.Count(x=>x.Host.get_Parameter(M).AsString()=="FH-RECESS")==7,"host");
 Check(all.Select(x=>x.get_Parameter(M).AsString()).Distinct().Count()==74+added,"marks");Check(All<Opening>(d).Count(x=>x.Category.Id.Value==(long)BuiltInCategory.OST_ShaftOpening)==7,"openings");Log((74+added)+" windows + 7 roof openings");
 var roofs=All<ExtrusionRoof>(d).Single();
 var slab=All<Floor>(d).Single(x=>x.get_Parameter(M).AsString()=="FH-DECK");
 var options=new SolidCurveIntersectionOptions();
 Func<Element,double,double,bool> hit=(element,x,y)=>{
 var line=Line.CreateBound(new XYZ(x/.3048,y/.3048,-5/.3048),new XYZ(x/.3048,y/.3048,1/.3048));
 return element.get_Geometry(new Options()).OfType<Solid>().Any(s=>s.Volume>0&&s.IntersectWithCurve(line,options).SegmentCount>0);};
 Check(All<Wall>(d).Count(x=>(x.get_Parameter(M).AsString()??"").StartsWith("FH-CHEEK-"))==14,"panels");
 foreach(var row in Lines("groups.tsv")){
 var a=row.Split('\t');var x=F(a[1])*.3048;
 foreach(double dx in new[]{-.72,0,.72})foreach(double y in new[]{-3.0,-2.1,-1.2}){
 Check(!hit(roofs,x+dx,y)&&hit(slab,x+dx,y),"void or deck "+a[0]);}
 Check(hit(roofs,x-1.32,-2.1)&&hit(roofs,x+1.32,-2.1),"roof margins");Log("Verified "+a[0]);}
 var delta=(initial-roofs.get_Geometry(new Options()).OfType<Solid>().Sum(o=>o.Volume))*.0283168466;
 var expected=7*2.06*2.22*Math.Sqrt(1+Math.Pow(2.56/2.84,2))*((RoofType)d.GetElement(roofs.GetTypeId())).GetCompoundStructure().GetWidth()*.3048;
 Log("Expected "+expected+" actual "+delta);Check(Math.Abs(expected-delta)<.002,"volume"); var cols=All<FamilyInstance>(d).Where(x=>x.Category.Id.Value==(long)BuiltInCategory.OST_Columns).ToList();
 Check(cols.Count==8,"column count");var bottom=All<Floor>(d).Single(q=>q.get_Parameter(M).AsString()=="FH-BASE").get_BoundingBox(null).Max.Z;
 foreach(var col in cols){
 var box=col.get_BoundingBox(null);Check(Math.Abs(box.Min.Z-bottom)<.001,"foot");
 Log(col.get_Parameter(M).AsString()+" height "+(box.Max.Z-box.Min.Z)*.3048+" gap "+(slab.get_BoundingBox(null).Min.Z-box.Max.Z)*.3048);
 Check(Math.Abs((box.Max.Z-box.Min.Z)*.3048-6.4)<.001&&Math.Abs(slab.get_BoundingBox(null).Min.Z-box.Max.Z)<.001,"column alignment");}
 var groundWall=All<Wall>(d).Single(x=>x.get_Parameter(M).AsString()=="FH-LOBBY");
 var hosted=All<FamilyInstance>(d).Where(x=>x.Host!=null&&x.Host.Id==groundWall.Id).ToList();
 Check(hosted.Count==27&&hosted.Count(x=>x.Category.Id.Value==(long)BuiltInCategory.OST_Doors)==2,"ground host");
 foreach(var item in hosted){
 var point=((LocationPoint)item.Location).Point;
 var sill=item.Category.Id.Value==(long)BuiltInCategory.OST_Doors?0:item.get_Parameter(S).AsDouble();
 Check(Math.Abs(point.Z-bottom-sill)<.001,"sill position");}
 Log("27 lobby inserts verified");
 var trial=all.Where(w=>w.get_Parameter(M).AsString().StartsWith("TRIAL-")).ToList();
 Check(trial.Count==added,"trial count");
 foreach(var w in trial){
 string key=w.get_Parameter(M).AsString();
 var fields=key.Split('-');
 int face=int.Parse(fields[2]),idx=int.Parse(fields[3]),tierIndex=int.Parse(fields[1]);
 double u=(idx+.5)/(face==1?rearCount:flank);
 double startY=new[]{-.62,-.52,0.0}[tierIndex];
 var xyz=((LocationPoint)w.Location).Point*.3048;
 Check(Math.Abs(xyz.X-(face==1?25.2*u:face==0?0:25.2))<.001&&Math.Abs(xyz.Y-(face==1?rear:startY+(rear-startY)*(face==0?u:1-u)))<.001,"window XY "+key);
 Check(key.StartsWith(w.Host.get_Parameter(M).AsString()+"-"),"wrong host");
 var l=(Level)d.GetElement(w.LevelId);
 Check(Math.Abs(((LocationPoint)w.Location).Point.Z-l.ProjectElevation-w.get_Parameter(S).AsDouble())<.001,"level");}
 foreach(var f in All<Floor>(d).Where(f=>new[]{"FH-BASE","FH-DECK","TRIAL-UPPER","TRIAL-CAP"}.Contains(f.get_Parameter(M).AsString()))){
 var solids=f.get_Geometry(new Options()).OfType<Solid>().Where(q=>q.Volume>0).ToList();
 foreach(double x in new[]{1.8,12.6,23.4})foreach(double y in new[]{1.0,rear/2,rear-.4}){
 var ray=Line.CreateBound(new XYZ(x,y,-12)/.3048,new XYZ(x,y,6)/.3048);
 Check(solids.Any(q=>q.IntersectWithCurve(ray,options).SegmentCount>0),"floor void");}
 Log("deck verified "+f.get_Parameter(M).AsString());}
 foreach(var g in trial.GroupBy(x=>x.Symbol.Id)){
 var par=g.First().Symbol.get_Parameter(W);
 double width=par.AsDouble();
 var walls=g.Select(x=>x.Host).Cast<Wall>().Distinct().ToList();
 double before=walls.Sum(x=>Vol(x));
 using(var probe=new Transaction(d,"Test width")){
 probe.Start();Check(par.Set(width+50/304.8),"edit width");d.Regenerate();
 double after=walls.Sum(x=>Vol(x));
 Check(after<before,"wall cuts unchanged");
 Log(g.Count()+" windows +50mm; host volume loss m3="+(before-after)*.0283168466);
 Check(probe.RollBack()==TransactionStatus.RolledBack,"rollback");}
 Check(Math.Abs(walls.Sum(x=>Vol(x))-before)<1e-5,"volume restore");}
 Log(added+" side and rear verified");
 foreach(var v in All<View3D>(d).Where(x=>x.Name.Contains(" - Fullerton"))){
var o=new ImageExportOptions{FilePath=P(v.Name.Substring(0,2)),ExportRange=ExportRange.SetOfViews,ZoomType=ZoomFitType.FitToPage,PixelSize=3200,HLRandWFViewsFileType=ImageFileType.PNG,ShadowViewsFileType=ImageFileType.PNG};
 o.SetViewsAndSheets(new List<ElementId>{v.Id});d.ExportImage(o);}
 d.Close(false);d=null;File.WriteAllText(P("result.txt"),"PASS");
 }catch(Exception e){File.WriteAllText(P("result.txt"),"FAIL "+e);}
 finally{if(d!=null&&d.IsValidObject&&!d.IsModifiable)d.Close(false);}
 }}
