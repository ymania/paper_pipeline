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
 public Result OnStartup(UIControlledApplication app){var sync=new AxisSync(app.ActiveAddInId,P("links.tsv"));
 UpdaterRegistry.RegisterUpdater(sync,true);
 UpdaterRegistry.AddTrigger(sync.GetUpdaterId(),new ElementClassFilter(typeof(Grid)),Element.GetChangeTypeAny());
 File.WriteAllText(P("ready.txt"),"registered");
 if(!File.Exists(P("claimed.lock")))app.Idling+=Run;return Result.Succeeded;}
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
 var rows=Lines("scene.tsv").Select(line=>line.Split('\t')).ToList();
 d=app.NewProjectDocument(Lines("template.txt")[0]);
 var ids=new Dictionary<string,string>();
 var grids=new Dictionary<string,Grid>();
 var chains=new List<string>();
 var dims=new List<string>();
 var levels=new Dictionary<string,Level>();
 var walls=new Dictionary<string,Wall>();
 var types=new Dictionary<string,FamilySymbol>();
 var layers=new Dictionary<string,WallType>();
 using(var tx=new Transaction(d,"Compile scene")){
 tx.Start();
 var template=All<WallType>(d).First(w=>w.Kind==WallKind.Basic&&w.GetCompoundStructure()!=null&&w.GetCompoundStructure().LayerCount==1);
 var sym=All<FamilySymbol>(d).First(s=>s.Category!=null&&s.Category.Id.Value==(long)BuiltInCategory.OST_Windows&&s.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted&&Writable(s,W)&&Writable(s,H));
 bool ready=false;
 foreach(var r in rows.OrderBy(item=>item[0]=="Beam"?1:0)){
 if(r[0]=="Level"){
 double z=F(r[2]);
 var level=All<Level>(d).FirstOrDefault(l=>Math.Abs(l.ProjectElevation-z)<1e-6)??Level.Create(d,z);
 levels.Add(r[1],level);ids.Add(r[1],level.UniqueId);
 }else if(r[0]=="Wall"){
 if(!layers.ContainsKey(r[7])){
 var wt=(WallType)template.Duplicate("AB-Wall-"+layers.Count);
 var cs=wt.GetCompoundStructure();cs.SetLayerWidth(0,F(r[7]));wt.SetCompoundStructure(cs);layers.Add(r[7],wt);}
 var lv=levels[r[2]];
 var axis=Line.CreateBound(new XYZ(F(r[3]),F(r[4]),lv.ProjectElevation),new XYZ(F(r[5]),F(r[6]),lv.ProjectElevation));
 var wall=Wall.Create(d,axis,layers[r[7]].Id,lv.Id,F(r[8]),0,false,false);
 wall.get_Parameter(M).Set(r[1]);walls.Add(r[1],wall);
 }else if(r[0]=="Floor"||r[0]=="Roof"){
 var corners=new List<XYZ>();
 for(int u=5;u<r.Length;u+=2)corners.Add(new XYZ(F(r[u]),F(r[u+1]),F(r[4])));
 var loop=new CurveLoop();var edgeList=new CurveArray();
 for(int u=0;u<corners.Count;u++){
 var edge=Line.CreateBound(corners[u],corners[(u+1)%corners.Count]);loop.Append(edge);edgeList.Append(edge);}
 Element slab;
 if(r[0]=="Floor")slab=Floor.Create(d,new List<CurveLoop>{loop},Floor.GetDefaultFloorType(d,false),levels[r[2]].Id);
 else{
 d.Regenerate(); ModelCurveArray outline=new ModelCurveArray();
 var roofType=All<RoofType>(d).First(rt=>rt.GetCompoundStructure()!=null); Log("roof "+roofType.Name+" "+levels[r[2]].Name+" edges "+edgeList.Size); var roof=d.Create.NewFootPrintRoof(edgeList,levels[r[2]],roofType,out outline);
 foreach(ModelCurve curve in outline)roof.set_DefinesSlope(curve,false);
 slab=roof;}
 slab.get_Parameter(M).Set(r[1]);
 }else if(r[0]=="Window"||r[0]=="Door"){
 bool door=r[0]=="Door";
 var source=door?All<FamilySymbol>(d).First(q=>q.Category!=null&&q.Category.Id.Value==(long)BuiltInCategory.OST_Doors&&q.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted&&Writable(q,W)&&Writable(q,H)):sym;
 if(!types.ContainsKey(r[3])){
 var type=(FamilySymbol)source.Duplicate("AB-"+r[3]);
 type.get_Parameter(W).Set(F(r[6]));type.get_Parameter(H).Set(F(r[7]));type.Activate();types.Add(r[3],type);d.Regenerate();}
 var host=walls[r[2]];var level=(Level)d.GetElement(host.LevelId);
 var win=d.Create.NewFamilyInstance(new XYZ(F(r[4]),F(r[5]),level.ProjectElevation+F(r[8])),types[r[3]],host,level,StructuralType.NonStructural);
 if(!door)win.get_Parameter(S).Set(F(r[8]));win.get_Parameter(M).Set(r[1]);
 }else if(r[0]=="Grid"){
 bool x=r[2]=="X";double a=F(r[3]),lo=F(r[4]),hi=F(r[5]);
 var g=Grid.Create(d,Line.CreateBound(x?new XYZ(a,lo,0):new XYZ(lo,a,0),x?new XYZ(a,hi,0):new XYZ(hi,a,0)));
 g.Name=r[1];grids.Add(r[1],g);ids.Add(r[1],g.UniqueId);
 }else if(r[0]=="Column"||r[0]=="Beam"){
 bool col=r[0]=="Column";
 var category=col?BuiltInCategory.OST_StructuralColumns:BuiltInCategory.OST_StructuralFraming;
 var fs=All<FamilySymbol>(d).First(f=>f.Category!=null&&f.Category.Id.Value==(long)category);
 if(!fs.IsActive){fs.Activate();d.Regenerate();}
 var lv=levels[r[2]];FamilyInstance member;
 if(col){
 member=d.Create.NewFamilyInstance(new XYZ(F(r[4]),F(r[5]),0),fs,lv,StructuralType.Column);
 member.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).Set(levels[r[3]].Id);
 member.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM).Set(0.0);
 member.get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM).Set(0.0);
 }else{
 if(!ready){d.Regenerate();ready=true;}
 var axis=Line.CreateBound(new XYZ(F(r[3]),F(r[4]),lv.ProjectElevation),new XYZ(F(r[5]),F(r[6]),lv.ProjectElevation));
 member=d.Create.NewFamilyInstance(axis,fs,lv,StructuralType.Beam);}
 member.get_Parameter(M).Set(r[1]);ids.Add(r[1],member.UniqueId);
 }else throw new InvalidOperationException("unknown op");}
 if(grids.Count>0){
 d.Regenerate();
 var plan=ViewPlan.Create(d,All<ViewFamilyType>(d).First(t=>t.ViewFamily==ViewFamily.FloorPlan).Id,levels.Values.OrderBy(l=>l.ProjectElevation).First().Id);
 plan.Name="AB-Frame";
 foreach(var lv in levels.Values){
 var hosted=All<FamilyInstance>(d).Where(f=>f.Host is Wall&&f.Host.LevelId==lv.Id).ToList();
 if(hosted.Count==0)continue;
 var sheet=lv.Id==plan.GenLevel.Id?plan:ViewPlan.Create(d,plan.GetTypeId(),lv.Id);
 if(sheet.Id!=plan.Id)sheet.Name="AB-Openings-"+chains.Count;
 foreach(var batch in hosted.GroupBy(f=>f.Host.Id)){
 var axis=(Line)((LocationCurve)batch.First().Host.Location).Curve;
 var dir=axis.Direction;var normal=dir.CrossProduct(XYZ.BasisZ);
 var refs=new ReferenceArray();
 foreach(var f in batch.OrderBy(f=>((LocationPoint)f.Location).Point.DotProduct(dir))){
 foreach(var side in new[]{FamilyInstanceReferenceType.Left,FamilyInstanceReferenceType.Right}){
 var rr=f.GetReferences(side);
 Check(rr.Count>0,"missing "+side+" "+f.Name);
 refs.Append(rr[0]);}}
 var chain=d.Create.NewDimension(sheet,Line.CreateUnbound(axis.GetEndPoint(0)+normal*F("0.9"),dir),refs);
 chains.Add(chain.UniqueId);}}
 Log("chains "+chains.Count);
 foreach(string axisName in new[]{"X","Y"}){
 var group=rows.Where(r=>r[0]=="Grid"&&r[2]==axisName).OrderBy(r=>F(r[3])).ToArray();
 for(int i=1;i<group.Length;i++){
 var refs=new ReferenceArray();refs.Append(new Reference(grids[group[i-1][1]]));refs.Append(new Reference(grids[group[i][1]]));
 double offset=F(group[i][4])+1;
 var line=axisName=="X"?Line.CreateUnbound(new XYZ(0,offset,0),XYZ.BasisX):Line.CreateUnbound(new XYZ(offset,0,0),XYZ.BasisY);
 dims.Add(d.Create.NewDimension(plan,line,refs).UniqueId);}}}

 var view=View3D.CreateIsometric(d,All<ViewFamilyType>(d).First(v=>v.ViewFamily==ViewFamily.ThreeDimensional).Id);
 view.Name="AB36";view.DisplayStyle=DisplayStyle.Shading;
 view.SetCategoryHidden(new ElementId(BuiltInCategory.OST_Levels),true);
 StartingViewSettings.GetStartingViewSettings(d).ViewId=view.Id;
 Check(tx.Commit()==TransactionStatus.Committed,"commit");}
 foreach(var warning in d.GetWarnings())Log(warning.GetDescriptionText());
 Log("warnings "+d.GetWarnings().Count);
 var links=new List<string>();
 foreach(var r in rows.Where(r=>r[0]=="Column"||r[0]=="Beam")){
 var parts=new List<string>{ids[r[1]],r[0]};
 for(int k=r[0]=="Column"?4:3;k<6;k+=2){
 foreach(string axis in new[]{"X","Y"}){
 double value=F(r[k+(axis=="X"?0:1)]);
 var match=rows.Single(a=>a[0]=="Grid"&&a[2]==axis&&Math.Abs(F(a[3])-value)<1e-6);
 parts.Add(ids[match[1]]);}}
 links.Add(string.Join("\t",parts));}
 File.WriteAllLines(P("links.tsv"),links);
 var path=P("Scene.rvt");d.SaveAs(path);d.Close(false);d=app.OpenDocumentFile(path);
 var doors=All<FamilyInstance>(d).Where(w=>w.Category!=null&&w.Category.Id.Value==(long)BuiltInCategory.OST_Doors).ToDictionary(w=>w.get_Parameter(M).AsString());
 var decks=All<Floor>(d).Cast<Element>().Concat(All<FootPrintRoof>(d)).ToDictionary(e=>e.get_Parameter(M).AsString());
 Check(decks.Count==rows.Count(r=>r[0]=="Floor"||r[0]=="Roof")&&doors.Count==rows.Count(r=>r[0]=="Door"),"deck or door counts");
 foreach(var r in rows.Where(x=>x[0]=="Floor"||x[0]=="Roof")){
 double area=decks[r[1]].get_Parameter(BuiltInParameter.HOST_AREA_COMPUTED).AsDouble()*.3048*.3048;
 Log(r[1]+" m2 "+area);
 Check(Math.Abs(area-double.Parse(r[3],CultureInfo.InvariantCulture))<.01,"area "+r[1]);}
 Log("doors "+doors.Count);
 var actual=All<Wall>(d).ToDictionary(w=>w.get_Parameter(M).AsString());
 var windows=All<FamilyInstance>(d).Where(w=>w.Category!=null&&w.Category.Id.Value==(long)BuiltInCategory.OST_Windows).ToDictionary(w=>w.get_Parameter(M).AsString());
 Check(actual.Count==walls.Count&&windows.Count==rows.Count(r=>r[0]=="Window"),"counts");
 foreach(var r in rows){
 if(r[0]=="Wall")Check(Math.Abs(actual[r[1]].Width-F(r[7]))<.001,"thickness");
 if(r[0]!="Window"&&r[0]!="Door")continue;
 var win=r[0]=="Door"?doors[r[1]]:windows[r[1]];var wall=actual[r[2]];
 var level=(Level)d.GetElement(wall.LevelId);
 var expected=new XYZ(F(r[4]),F(r[5]),level.ProjectElevation+F(r[8]));
 Check(win.Host.Id==wall.Id&&((LocationPoint)win.Location).Point.DistanceTo(expected)<.001,"placement "+r[1]);
 Check(Math.Abs(win.Symbol.get_Parameter(W).AsDouble()-F(r[6]))<.001&&Math.Abs(win.Symbol.get_Parameter(H).AsDouble()-F(r[7]))<.001,"size");}
 int segments=0;
 foreach(string uid in chains){
 var ch=(Dimension)d.GetElement(uid);
 Check(ch.IsValidObject&&ch.References.Size>=2,"chain refs");
 segments+=Math.Max(1,ch.NumberOfSegments);}
 Log("segments "+segments);
 foreach(var dimId in dims){
 foreach(int endpoint in new[]{0,1}){
 var dim=(Dimension)d.GetElement(dimId);
 double span=dim.Value.Value;Log("span m "+span*.3048);
 var grid=(Grid)d.GetElement(dim.References.get_Item(endpoint));
 if(endpoint==0&&dims.Any(k=>((Dimension)d.GetElement(k)).References.get_Item(1).ElementId==grid.Id))continue;
 using(var group=new TransactionGroup(d,"Check axis")){
 group.Start();
 using(var edit=new Transaction(d,"Axis association")){
 edit.Start();ElementTransformUtils.MoveElement(d,grid.Id,((Line)dim.Curve).Direction*F("0.1"));
 Check(edit.Commit()==TransactionStatus.Committed,"axis commit");}
 var moved=rows.Where(r=>r[0]=="Column").Count(r=>Math.Abs(((LocationPoint)d.GetElement(ids[r[1]]).Location).Point.X-F(r[4]))>.01||Math.Abs(((LocationPoint)d.GetElement(ids[r[1]]).Location).Point.Y-F(r[5]))>.01);
 int ends=0;
 foreach(var r in rows.Where(r=>r[0]=="Beam")){
 var c=((LocationCurve)d.GetElement(ids[r[1]]).Location).Curve;
 for(int u=0;u<2;u++)if(Math.Abs(c.GetEndPoint(u).X-F(r[3+2*u]))>.01||Math.Abs(c.GetEndPoint(u).Y-F(r[4+2*u]))>.01)ends++;}

 foreach(string entry in links){
 var parts=entry.Split('\t');var obj=d.GetElement(parts[0]);
 for(int i=2;i<parts.Length;i+=2){
 var pt=parts[1]=="Column"?((LocationPoint)obj.Location).Point:((LocationCurve)obj.Location).Curve.GetEndPoint((i-2)/2);
 var gx=(Grid)d.GetElement(parts[i]);var gy=(Grid)d.GetElement(parts[i+1]);
 Check(Math.Abs(pt.X-gx.Curve.GetEndPoint(0).X)<.0001&&Math.Abs(pt.Y-gy.Curve.GetEndPoint(0).Y)<.0001,"member mismatch "+entry);}}
 Log(grid.Name+" moved columns "+moved+" beam ends "+ends);
 Check(Math.Abs(Math.Abs(dim.Value.Value-span)-F("0.1"))<1e-5,"dimension response");group.RollBack();}
 Check(Math.Abs(dim.Value.Value-span)<1e-5,"dimension restore");}}
 var read=new List<string>();
 foreach(var r in rows){
 string key=r[1];
 Element e=ids.ContainsKey(key)?d.GetElement(ids[key]):r[0]=="Wall"?(Element)actual[key]:r[0]=="Door"?doors[key]:r[0]=="Window"?windows[key]:decks[key];
 Check(e!=null,"missing "+key);
 if(r[0]=="Column"){
 var point=((LocationPoint)e.Location).Point;
 Check(Math.Abs(point.X-F(r[4]))<.001&&Math.Abs(point.Y-F(r[5]))<.001&&e.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).AsElementId()==d.GetElement(ids[r[3]]).Id,"column "+key);}
 if(r[0]=="Beam")Check(Math.Abs(((LocationCurve)e.Location).Curve.Length-Math.Sqrt(Math.Pow(F(r[5])-F(r[3]),2)+Math.Pow(F(r[6])-F(r[4]),2)))<.001,"beam span "+key);
 read.Add(key+"\t"+r[0]+"\t"+e.UniqueId);}
 File.WriteAllLines(P("readback.tsv"),read);
 Log("levels "+levels.Count+" walls "+actual.Count+" windows "+windows.Count);
 Action verifyChains=()=>{
 int count=0;
 foreach(var cid in chains){
 var chain=(Dimension)d.GetElement(cid);
 for(int i=0;i<chain.References.Size;i+=2){
 var f=(FamilyInstance)d.GetElement(chain.References.get_Item(i));
 double value=chain.NumberOfSegments>0?chain.Segments.get_Item(i).Value.Value:chain.Value.Value;
 Check(Math.Abs(value-f.Symbol.get_Parameter(W).AsDouble())<.001,"chain width "+f.Name+" "+value*.3048);count++;}}
 Log("width checks "+count);};
 verifyChains();
 foreach(var batch in windows.Values.GroupBy(w=>w.Symbol.Id)){
 var par=batch.First().Symbol.get_Parameter(W);
 double before=actual.Values.Sum(w=>Vol(w));
 using(var t=new Transaction(d,"width test")){
 t.Start();par.Set(par.AsDouble()+50/304.8);d.Regenerate();
 verifyChains();
 double delta=(before-actual.Values.Sum(w=>Vol(w)))*Math.Pow(.3048,3);
 Check(delta>0,"window cut");Log(batch.Count()+" instances volume delta "+delta);
 t.RollBack();}
 Check(Math.Abs(before-actual.Values.Sum(w=>Vol(w)))<.0001,"restore");}
 foreach(var pair in doors){
 var door=pair.Value;var width=door.Symbol.get_Parameter(W);double orig=width.AsDouble();
 using(var tx=new Transaction(d,"Door edit test")){
 tx.Start();width.Set(orig+F("0.05"));d.Regenerate();
 verifyChains();
 Check(Math.Abs(width.AsDouble()-orig-F("0.05"))<1e-6,"door width");
 Log(pair.Key+" edited width m "+width.AsDouble()*.3048);tx.RollBack();}
 Check(Math.Abs(width.AsDouble()-orig)<1e-6,"door restore");}
 var o=new ImageExportOptions{FilePath=P("Preview"),ExportRange=ExportRange.SetOfViews,ZoomType=ZoomFitType.FitToPage,PixelSize=1400,HLRandWFViewsFileType=ImageFileType.PNG};
 o.SetViewsAndSheets(new List<ElementId>{All<View3D>(d).Single(v=>v.Name=="AB36").Id});d.ExportImage(o);
 if(dims.Count>0){o.FilePath=P("Plan");o.SetViewsAndSheets(new List<ElementId>{All<ViewPlan>(d).Single(v=>v.Name=="AB-Frame").Id});d.ExportImage(o);}
 File.WriteAllText(P("result.txt"),"PASS");
 }catch(Exception ex){File.WriteAllText(P("result.txt"),"FAIL "+ex);}
 finally{if(d!=null&&d.IsValidObject&&!d.IsModifiable)d.Close(false);}
 }}


public class AxisSync:IUpdater {
 readonly UpdaterId id;readonly string path;
 public AxisSync(AddInId app,string file){id=new UpdaterId(app,new Guid("557fa821-4012-4e04-a4db-c219ea244236"));path=file;}
 public UpdaterId GetUpdaterId(){return id;}
 public string GetUpdaterName(){return "AutoBIM AxisSync";}
 public string GetAdditionalInformation(){return "Reposition frame members on tagged grid edits";}
 public ChangePriority GetChangePriority(){return ChangePriority.FreeStandingComponents;}
 public void Execute(UpdaterData data){
 File.AppendAllText(path+".log","called "+data.GetModifiedElementIds().Count+"\n");
 if(!File.Exists(path))return;
 var d=data.GetDocument();
 var changed=new HashSet<string>(data.GetModifiedElementIds().Select(k=>d.GetElement(k).UniqueId));
 foreach(var line in File.ReadAllLines(path)){
 var r=line.Split('\t');if(!r.Skip(2).Any(changed.Contains))continue;
 File.AppendAllText(path+".log",r[1]+"\n");var member=d.GetElement(r[0]);if(member==null)continue;
 Func<int,XYZ,XYZ> target=(i,old)=>{
 var x=d.GetElement(r[i]) as Grid;var y=d.GetElement(r[i+1]) as Grid;
 if(x==null||y==null)return old;
 return new XYZ(changed.Contains(r[i])?x.Curve.GetEndPoint(0).X:old.X,changed.Contains(r[i+1])?y.Curve.GetEndPoint(0).Y:old.Y,old.Z);};
 if(r[1]=="Column"){
 var loc=(LocationPoint)member.Location;var pt=target(2,loc.Point);
 if(!pt.IsAlmostEqualTo(loc.Point))loc.Point=pt;}
 else{
 var loc=(LocationCurve)member.Location;var c=loc.Curve;
 var a=target(2,c.GetEndPoint(0));var b=target(4,c.GetEndPoint(1));
 if(!a.IsAlmostEqualTo(c.GetEndPoint(0))||!b.IsAlmostEqualTo(c.GetEndPoint(1)))loc.Curve=Line.CreateBound(a,b);}
 }}
}
