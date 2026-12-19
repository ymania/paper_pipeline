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
 double Volume(GeometryElement geometry){
 double sum=0;
 foreach(GeometryObject g in geometry){
 var nested=g as GeometryInstance;
 if(nested!=null)sum+=Volume(nested.GetInstanceGeometry());
 var solid=g as Solid;
 if(solid!=null&&solid.Faces.Size>0)sum+=Math.Abs(solid.Volume);}
 return sum;}
 void Probe(Document doc,List<FamilyInstance> items,HashSet<string> targets){
 Func<FamilyInstance,double> volume=i=>Volume(i.get_Geometry(new Options()));
 var before=items.ToDictionary(i=>i.Id,i=>volume(i));
 Check(before.Values.All(x=>x>0),"empty solid");
 var types=items.Select(i=>i.Symbol).GroupBy(s=>s.Id).Select(g=>g.First()).Where(s=>targets.Contains(s.Family.Name)).ToList();
 Check(types.Count==targets.Count&&types.Count>0,"editable types");
 foreach(var sym in types){
 var hp=sym.LookupParameter("AB_Height");
 Check(hp!=null&&!hp.IsReadOnly&&hp.AsDouble()>0,"missing height "+sym.Family.Name);
 double h=hp.AsDouble(),delta=100/304.8;
 using(var t=new Transaction(doc,"AB height probe")){
 t.Start();
 Check(hp.Set(h+delta),"set height");
 doc.Regenerate();
 Check(Math.Abs(hp.AsDouble()-h-delta)<1e-7,"height readback");
 foreach(var i in items){
 bool linked=i.Symbol.Id.Equals(sym.Id);
 double ratio=volume(i)/before[i.Id];
 double want=linked?1+delta/h:1;
 File.AppendAllText(P("edits.tsv"),String.Join("\t",sym.Family.Name,i.get_Parameter(M).AsString(),linked?"linked":"control",want.ToString("R",CultureInfo.InvariantCulture),ratio.ToString("R",CultureInfo.InvariantCulture))+Environment.NewLine);
 Check(Math.Abs(ratio-want)<1e-6,"volume "+sym.Family.Name);}
 Check(t.RollBack()==TransactionStatus.RolledBack,"rollback");}
 Check(Math.Abs(sym.LookupParameter("AB_Height").AsDouble()-h)<1e-7,"restore height");
 Check(items.All(i=>Math.Abs(volume(i)/before[i.Id]-1)<1e-6),"restore solids");
 Log("restored "+sym.Family.Name);}
 }

 string Tag(FamilyInstance i){return i.get_Parameter(M).AsString();}
 double Z(FamilyInstance i){return ((LocationPoint)i.Location).Point.Z;}
 XYZ PointOf(FamilyInstance i){return ((LocationPoint)i.Location).Point;}
 List<string[]> GridRows(string title){
 return File.Exists(P("grid.tsv"))?Lines("grid.tsv").Select(s=>s.Split('\t')).Where(r=>r[0]==title).ToList():new List<string[]>();}
 void BindGrid(Document doc,string title,List<FamilyInstance> items){
 var grid=GridRows(title);
 if(grid.Count==0)return;
 var plan=All<ViewPlan>(doc).First(v=>!v.IsTemplate&&v.ViewType==ViewType.FloorPlan);
 var plane=doc.Create.NewReferencePlane(new XYZ(0,-50,0),new XYZ(0,50,0),XYZ.BasisZ,plan);
 plane.Name="AB_GridOrigin";plane.Pinned=true;
 doc.Regenerate();
 foreach(var g in grid.GroupBy(r=>r[1])){
 var driver=GlobalParameter.Create(doc,"ABSpan_"+g.Key,SpecTypeId.Length);
 driver.SetValue(new DoubleParameterValue(F(g.First()[3])));
 var labels=new Dictionary<int,GlobalParameter>();
 foreach(var r in g){
 int step=Math.Abs(int.Parse(r[4]));
 if(step==0)continue;
 if(!labels.ContainsKey(step)){
 var label=GlobalParameter.Create(doc,"ABX_"+g.Key+"_"+step,SpecTypeId.Length);
 label.SetFormula(driver.Name+" * "+step+" / "+r[5]);
 labels.Add(step,label);}
 var obj=items.Single(i=>Tag(i)==r[2]);
 var center=obj.GetReferences(FamilyInstanceReferenceType.CenterLeftRight);
 Check(center!=null&&center.Count>0,"no column center "+r[2]);
 var refs=new ReferenceArray();refs.Append(plane.GetReference());refs.Append(center[0]);
 var pos=PointOf(obj);
 var dim=doc.Create.NewDimension(plan,Line.CreateBound(new XYZ(0,pos.Y,0),new XYZ(pos.X,pos.Y,0)),refs);
 Check(dim!=null&&labels[step].CanLabelDimension(dim.Id),"grid dimension "+r[2]);
 labels[step].LabelDimension(dim.Id);}
 Log("grid "+g.Key+" "+g.Count());}
 }
 void CheckGrid(Document doc,string title,List<FamilyInstance> items){
 var original=items.ToDictionary(Tag,PointOf);
 foreach(var g in GridRows(title).GroupBy(r=>r[1])){
 var gp=All<GlobalParameter>(doc).Single(a=>a.Name=="ABSpan_"+g.Key);
 var rows=g.ToDictionary(r=>r[2]);
 double span=F(g.First()[3]);
 using(var tx=new Transaction(doc,"Span test")){
 tx.Start();gp.SetValue(new DoubleParameterValue(span-100/304.8));doc.Regenerate();
 foreach(var obj in items){
 var id=Tag(obj);
 double fraction=rows.ContainsKey(id)?double.Parse(rows[id][4])/int.Parse(rows[id][5]):0;
 var diff=(PointOf(obj)-original[id])*304.8;
 File.AppendAllText(P("span.tsv"),String.Join("\t",title,g.Key,id,diff.X.ToString("R",CultureInfo.InvariantCulture),diff.Y.ToString("R",CultureInfo.InvariantCulture),diff.Z.ToString("R",CultureInfo.InvariantCulture))+Environment.NewLine);
 Check((diff+XYZ.BasisX*(100*fraction)).GetLength()<.01,"span motion "+id);}
 Check(tx.RollBack()==TransactionStatus.RolledBack,"span rollback");}
 Check(items.All(i=>PointOf(i).DistanceTo(original[Tag(i)])*304.8<.01),"restore span");
 Log("span verified "+g.Key);}
 }

 void Link(Document doc,string title,List<FamilyInstance> items){
 var rows=Lines("links.tsv").Select(x=>x.Split('\t')).Where(r=>r[0]==title).ToList();
 if(rows.Count==0)return;
 var hs=rows.Where(r=>r[1]=="H").ToList();
 var zs=rows.Where(r=>r[1]=="Z").ToDictionary(r=>r[2]);
 var drivers=new Dictionary<string,ElementId>();
 var baseline=items.ToDictionary(Tag,PointOf);
 Func<string,double,GlobalParameter> create=(name,value)=>{
 var gp=GlobalParameter.Create(doc,name,SpecTypeId.Length);
 gp.SetValue(new DoubleParameterValue(value));return gp;};
 using(var tx=new Transaction(doc,"Support formulas")){
 tx.Start();
 foreach(var r in hs){
 if(!drivers.ContainsKey(r[4]))drivers.Add(r[4],create("ABH_"+r[4],F(r[3])).Id);
 var symbol=items.First(i=>i.Symbol.Family.Name==title+"-"+r[2]).Symbol;
 symbol.LookupParameter("AB_Height").AssociateWithGlobalParameter(drivers[r[4]]);}
 var formulas=new Dictionary<string,ElementId>();
 var levels=new Dictionary<string,Level>();
 var origin=All<Level>(doc).First(y=>Math.Abs(y.ProjectElevation)<.001);
 origin.Pinned=true; var elevation=All<ViewSection>(doc).First(v=>!v.IsTemplate&&v.ViewType==ViewType.Elevation);
 foreach(var r in zs.Values){
 var obj=items.Single(i=>Tag(i)==r[2]);
 string key=String.Join("|",r.Skip(3));
 if(!formulas.ContainsKey(key)){
 int n=formulas.Count;
 var terms=r.Skip(4).Select(x=>"ABH_"+x).ToList();
 if(Math.Abs(F(r[3]))>1e-7)terms.Add(create("ABFixed_"+n,F(r[3])).Name);
 var gp=create("ABZ_"+n,Z(obj));
 gp.SetFormula(String.Join(" + ",terms));formulas.Add(key,gp.Id);}
 if(!levels.ContainsKey(key)){
 var lev=Level.Create(doc,Z(obj));
 lev.Name="AB_Stack_"+levels.Count;
 doc.Regenerate();
 var refs=new ReferenceArray();refs.Append(new Reference(origin));refs.Append(new Reference(lev));
 var line=Line.CreateBound(XYZ.Zero,XYZ.BasisZ*Z(obj));
 var dim=doc.Create.NewDimension(elevation,line,refs);
 var gp=(GlobalParameter)doc.GetElement(formulas[key]);
 Check(gp.CanLabelDimension(dim.Id),"dimension");
 gp.LabelDimension(dim.Id);levels.Add(key,lev);}
 Check(obj.get_Parameter(BuiltInParameter.FAMILY_LEVEL_PARAM).Set(levels[key].Id),"level");
 doc.Regenerate();
 var offset=obj.get_Parameter(BuiltInParameter.INSTANCE_ELEVATION_PARAM);
 if(offset==null||offset.IsReadOnly)offset=obj.get_Parameter(BuiltInParameter.INSTANCE_FREE_HOST_OFFSET_PARAM);
 if(offset!=null&&!offset.IsReadOnly)offset.Set(0.0);
 }
 BindGrid(doc,title,items);
 Check(tx.Commit()==TransactionStatus.Committed,"links");}
 Check(items.All(i=>PointOf(i).DistanceTo(baseline[Tag(i)])<1e-5),"link changed initial model");
 doc.SaveAs(P(title+"_Linked.rvt"));
 Log("linked "+title+" "+drivers.Count+" "+zs.Count);
 }
 void TestLinks(Document doc,string title){
 var items=All<FamilyInstance>(doc).Where(i=>(Tag(i)??"").StartsWith(title+"-")).ToList();
 var rows=Lines("links.tsv").Select(x=>x.Split('\t')).Where(r=>r[0]==title).ToList();
 var zs=rows.Where(r=>r[1]=="Z").ToDictionary(r=>r[2]);
 CheckGrid(doc,title,items);
 var old=items.ToDictionary(Tag,Z);
 foreach(var key in rows.Where(r=>r[1]=="H").Select(r=>r[4]).Distinct()){
 var gp=All<GlobalParameter>(doc).Single(g=>g.Name=="ABH_"+key);
 double h=((DoubleParameterValue)gp.GetValue()).Value;
 using(var tx=new Transaction(doc,"Link probe")){
 tx.Start();gp.SetValue(new DoubleParameterValue(h+100/304.8));doc.Regenerate();
 foreach(var r in rows.Where(r=>r[1]=="H"&&r[4]==key)){
 var sym=items.First(i=>i.Symbol.Family.Name==title+"-"+r[2]).Symbol;
 Check(Math.Abs(sym.LookupParameter("AB_Height").AsDouble()-h-100/304.8)<1e-5,"height propagation");}
 foreach(var i in items){
 var id=Tag(i);
 double want=zs.ContainsKey(id)?100*zs[id].Skip(4).Count(x=>x==key):0;
 double actual=(Z(i)-old[id])*304.8;
 File.AppendAllText(P("motion.tsv"),key+"\t"+id+"\t"+want+"\t"+actual.ToString("R",CultureInfo.InvariantCulture)+Environment.NewLine);
 Check(Math.Abs(actual-want)<.01,"motion "+id);}
 Check(tx.RollBack()==TransactionStatus.RolledBack,"link rollback");}
 Check(items.All(i=>Math.Abs(Z(i)-old[Tag(i)])<1e-5),"restore positions");
 Log("tested "+title+" "+key);}
 }

 string dir=System.IO.Path.GetDirectoryName(typeof(Native).Assembly.Location);
 string P(string n){return System.IO.Path.Combine(dir,n);}
 string[] Lines(string n){return File.ReadAllLines(P(n));}
 double[] Values(string s,int skip){return s.Split('\t').Skip(skip).Select(x=>double.Parse(x,CultureInfo.InvariantCulture)/.3048).ToArray();}
 void Log(string s){File.AppendAllText(P("audit.txt"),s+Environment.NewLine);}
 void Check(bool ok,string s){if(!ok)throw new InvalidOperationException(s);}
 public Result OnStartup(UIControlledApplication app){app.Idling+=Run;return Result.Succeeded;}
 public Result OnShutdown(UIControlledApplication app){app.Idling-=Run;return Result.Succeeded;}
 BuiltInParameter M=BuiltInParameter.ALL_MODEL_MARK;
 double Vol(Wall w){return w.get_Parameter(BuiltInParameter.HOST_VOLUME_COMPUTED).AsDouble();}
 IEnumerable<T> All<T>(Document d) where T:Element{return new FilteredElementCollector(d).OfClass(typeof(T)).Cast<T>();}
 bool Writable(Element e,BuiltInParameter p){var a=e.get_Parameter(p);return a!=null&&!a.IsReadOnly&&a.StorageType==StorageType.Double;}

 double F(string s){return double.Parse(s,CultureInfo.InvariantCulture)/.3048;}
 bool ran;
 void Run(object sender,IdlingEventArgs args){
 if(ran)return;ran=true;
 var ui=(UIApplication)sender;var app=ui.Application;Document d=null;
 try{
 Func<string,string,bool> rx=(v,patt)=>System.Text.RegularExpressions.Regex.IsMatch(v,patt);
 var rows=Lines("program.tsv").Select(s=>s.Split('\t')).ToList();
 Check(rows.Count>0&&rows.All(r=>r.Length>=3&&r[0]=="AB23"&&(r[2]=="DEF"||r[2]=="PUT")),"program schema");
 var ids=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
 foreach(var group in rows.GroupBy(r=>r[1])){
 string title=group.Key;
 Check(ids.Add(title)&&rx(title,"^[A-Za-z][A-Za-z0-9_]{0,39}$")&&!rx(title.ToUpperInvariant(),"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$"),"scene id");
 Log(title);
 d=app.NewProjectDocument(Lines("template.txt")[0]);
 var parts=new Dictionary<string,Family>();
 Func<string,double,double,double,double,bool,Family> build=(name,w,l,h,ratio,round)=>{
 var fd=app.NewFamilyDocument(Lines("family.tsv")[0]);
 try{
 using(var t=new Transaction(fd,"Geometry")){
 t.Start();fd.OwnerFamily.FamilyCategory=Category.GetCategory(fd,BuiltInCategory.OST_GenericModel);
 var fm=fd.FamilyManager;fm.NewType(name);
 var plane=SketchPlane.Create(fd,Plane.CreateByNormalAndOrigin(XYZ.BasisZ,XYZ.Zero));
 Func<double,CurveArray> ring=scale=>{
 var loop=new CurveArray();
 if(round){for(int i=0;i<2;i++)loop.Append(Arc.Create(XYZ.Zero,scale*w/2,i*Math.PI,(i+1)*Math.PI,XYZ.BasisX,XYZ.BasisY));}
 else{
 var a=w*scale/2;var b=l*scale/2;
 var pts=new[]{new XYZ(-a,-b,0),new XYZ(a,-b,0),new XYZ(a,b,0),new XYZ(-a,b,0)};
 for(int i=0;i<4;i++)loop.Append(Line.CreateBound(pts[i],pts[(i+1)%4]));}
 return loop;};
 if(ratio==1){
 var loops=new CurveArrArray();loops.Append(ring(1));
 var body=fd.FamilyCreate.NewExtrusion(true,loops,plane,h);
 var par=fm.AddParameter("AB_Height",GroupTypeId.Geometry,SpecTypeId.Length,false);
 fm.Set(par,h);fm.AssociateElementParameterToFamilyParameter(body.get_Parameter(BuiltInParameter.EXTRUSION_END_PARAM),par);}
 else if(!round){
 var bottom=new CurveLoop();var upper=new CurveLoop();
 foreach(Curve c in ring(1))bottom.Append(c);
 foreach(Curve c in ring(ratio))upper.Append(c.CreateTransformed(Transform.CreateTranslation(XYZ.BasisZ*h)));
 var solid=GeometryCreationUtilities.CreateLoftGeometry(new List<CurveLoop>{bottom,upper},new SolidOptions(ElementId.InvalidElementId,ElementId.InvalidElementId));
 FreeFormElement.Create(fd,solid);} else{
 var vertical=SketchPlane.Create(fd,Plane.CreateByNormalAndOrigin(-XYZ.BasisY,XYZ.Zero));
 double r=w/2;var profile=new CurveArray();
 profile.Append(Line.CreateBound(XYZ.Zero,new XYZ(r,0,0)));
 profile.Append(Arc.Create(XYZ.Zero,r,0,Math.PI/2,XYZ.BasisX,XYZ.BasisZ));
 profile.Append(Line.CreateBound(new XYZ(0,0,r),XYZ.Zero));
 var loops=new CurveArrArray();loops.Append(profile);
 fd.FamilyCreate.NewRevolution(true,loops,vertical,Line.CreateBound(XYZ.Zero,XYZ.BasisZ*r),0,2*Math.PI);}
 Check(t.Commit()==TransactionStatus.Committed,"family");}
 fd.SaveAs(P(title+"-"+name+".rfa"));return fd.LoadFamily(d);
 }finally{fd.Close(false);}};
 foreach(var row in group.Where(r=>r[2]=="DEF")){
 Check(row.Length==9&&rx(row[3],"^[A-Za-z][A-Za-z0-9_]{0,39}$")&&!parts.ContainsKey(row[3]),"definition");
 double width=F(row[4]),depth=F(row[5]),height=F(row[6]),taper=double.Parse(row[7],CultureInfo.InvariantCulture);
 Check(width>0&&height>0&&taper>=0&&taper<=1&&(row[8]=="1"?depth==0:row[8]=="0"&&depth>0),"shape");
 parts.Add(row[3],build(row[3],width,depth,height,taper,row[8]=="1"));}
 var expected=new Dictionary<string,XYZ>();
 var families=new Dictionary<string,string>();
 int count=0;
 using(var tx=new Transaction(d,"Photo study")){
 tx.Start();
 var view=View3D.CreateIsometric(d,All<ViewFamilyType>(d).First(x=>x.ViewFamily==ViewFamily.ThreeDimensional).Id);
 view.Name="01 - "+title+" - Hypothesis";view.DisplayStyle=DisplayStyle.FlatColors;
 view.SetCategoryHidden(new ElementId(BuiltInCategory.OST_Levels),true);
 var dir=new XYZ(-.5,1,-.5).Normalize();
 view.SetOrientation(new ViewOrientation3D(-dir*400,dir.CrossProduct(XYZ.BasisZ.CrossProduct(dir)).Normalize(),dir));view.SaveOrientation();
 var fill=All<FillPatternElement>(d).First(x=>x.GetFillPattern().IsSolidFill).Id;
 var level=All<Level>(d).First(y=>Math.Abs(y.ProjectElevation)<.001);
 Action<string,double,double,double,string> put=(key,x,y,z,hex)=>{
 var sym=(FamilySymbol)d.GetElement(parts[key].GetFamilySymbolIds().First());
 if(!sym.IsActive){sym.Activate();d.Regenerate();}
 var obj=d.Create.NewFamilyInstance(new XYZ(x,y,z),sym,level,StructuralType.NonStructural);
 string mark=title+"-"+key+"-"+(++count);
 Check(obj.get_Parameter(M).Set(mark),"mark");
 expected.Add(mark,new XYZ(x,y,z));
 families.Add(mark,parts[key].Name);
 obj.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("Multi-view design hypothesis; assumed scale");
 var og=new OverrideGraphicSettings();og.SetSurfaceForegroundPatternId(fill);
 og.SetSurfaceForegroundPatternColor(new Color(Convert.ToByte(hex.Substring(0,2),16),Convert.ToByte(hex.Substring(2,2),16),Convert.ToByte(hex.Substring(4,2),16)));view.SetElementOverrides(obj.Id,og);};
 foreach(var row in group.Where(r=>r[2]=="PUT")){
 Check(row.Length==8&&parts.ContainsKey(row[3])&&rx(row[7],"^[0-9A-F]{6}$"),"placement");
 put(row[3],F(row[4]),F(row[5]),F(row[6]),row[7]);}
 Check(count>0,"empty model");
 StartingViewSettings.GetStartingViewSettings(d).ViewId=view.Id;Check(tx.Commit()==TransactionStatus.Committed,"commit");}
 Log("warnings "+d.GetWarnings().Count);
 var path=P(title+".rvt");d.SaveAs(path);d.Close(false);d=null;d=app.OpenDocumentFile(path);
 var instances=All<FamilyInstance>(d).Where(x=>(x.get_Parameter(M).AsString()??"").StartsWith(title+"-")).ToList();
 Check(instances.Count==count&&instances.All(x=>x.get_BoundingBox(null)!=null),"readback");
 foreach(var instance in instances){
 string id=instance.get_Parameter(M).AsString();
 var loc=instance.Location as LocationPoint;
 Check(expected.ContainsKey(id)&&loc!=null,"unexpected or duplicate "+id);
 double mm=loc.Point.DistanceTo(expected[id])*304.8;
 string actual=instance.Symbol.Family.Name;
 File.AppendAllText(P("readback.tsv"),id+"\t"+actual+"\t"+mm.ToString("R",CultureInfo.InvariantCulture)+Environment.NewLine);
 Check(mm<=1.0&&families[id]==actual,"family or placement mismatch "+id);
 expected.Remove(id);}
 Check(expected.Count==0,"missing instances");
 var targets=new HashSet<string>(group.Where(row=>row[2]=="DEF"&&double.Parse(row[7],CultureInfo.InvariantCulture)==1).Select(row=>title+"-"+row[3]));
 Probe(d,instances,targets);
 Log("reopened "+title+" "+count);
 var v=All<View3D>(d).Single(x=>x.Name.StartsWith("01 - "+title));
 var o=new ImageExportOptions{FilePath=P(title),ExportRange=ExportRange.SetOfViews,ZoomType=ZoomFitType.FitToPage,PixelSize=2600,HLRandWFViewsFileType=ImageFileType.PNG,ShadowViewsFileType=ImageFileType.PNG};
 o.SetViewsAndSheets(new List<ElementId>{v.Id});d.ExportImage(o);
 Link(d,title,instances);
 d.Close(false);d=null;
 if(File.Exists(P(title+"_Linked.rvt"))){
 d=app.OpenDocumentFile(P(title+"_Linked.rvt"));TestLinks(d,title);d.Close(false);d=null;}}
 File.WriteAllText(P("result.txt"),"PASS");
 }catch(Exception ex){File.WriteAllText(P("result.txt"),"FAIL "+ex);}
 finally{if(d!=null&&d.IsValidObject&&!d.IsModifiable)d.Close(false);}
 }}
