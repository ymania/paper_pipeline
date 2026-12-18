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
 var rows=Lines("scene.tsv").Select(line=>line.Split('\t')).ToList();
 d=app.NewProjectDocument(Lines("template.txt")[0]);
 var levels=new Dictionary<string,Level>();
 var walls=new Dictionary<string,Wall>();
 var types=new Dictionary<string,FamilySymbol>();
 var layers=new Dictionary<string,WallType>();
 using(var tx=new Transaction(d,"Compile scene")){
 tx.Start();
 var template=All<WallType>(d).First(w=>w.Kind==WallKind.Basic&&w.GetCompoundStructure()!=null&&w.GetCompoundStructure().LayerCount==1);
 var sym=All<FamilySymbol>(d).First(s=>s.Category!=null&&s.Category.Id.Value==(long)BuiltInCategory.OST_Windows&&s.Family.FamilyPlacementType==FamilyPlacementType.OneLevelBasedHosted&&Writable(s,W)&&Writable(s,H));
 foreach(var r in rows){
 if(r[0]=="Level"){
 double z=F(r[2]);
 var level=All<Level>(d).FirstOrDefault(l=>Math.Abs(l.ProjectElevation-z)<1e-6)??Level.Create(d,z);
 levels.Add(r[1],level);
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
 }else throw new InvalidOperationException("unknown op");}
 var view=View3D.CreateIsometric(d,All<ViewFamilyType>(d).First(v=>v.ViewFamily==ViewFamily.ThreeDimensional).Id);
 view.Name="AB36";view.DisplayStyle=DisplayStyle.Shading;
 view.SetCategoryHidden(new ElementId(BuiltInCategory.OST_Levels),true);
 StartingViewSettings.GetStartingViewSettings(d).ViewId=view.Id;
 Check(tx.Commit()==TransactionStatus.Committed,"commit");}
 Log("warnings "+d.GetWarnings().Count);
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
 Log("levels "+levels.Count+" walls "+actual.Count+" windows "+windows.Count);
 foreach(var batch in windows.Values.GroupBy(w=>w.Symbol.Id)){
 var par=batch.First().Symbol.get_Parameter(W);
 double before=actual.Values.Sum(w=>Vol(w));
 using(var t=new Transaction(d,"width test")){
 t.Start();par.Set(par.AsDouble()+50/304.8);d.Regenerate();
 double delta=(before-actual.Values.Sum(w=>Vol(w)))*Math.Pow(.3048,3);
 Check(delta>0,"window cut");Log(batch.Count()+" instances volume delta "+delta);
 t.RollBack();}
 Check(Math.Abs(before-actual.Values.Sum(w=>Vol(w)))<.0001,"restore");}
 var o=new ImageExportOptions{FilePath=P("Preview"),ExportRange=ExportRange.SetOfViews,ZoomType=ZoomFitType.FitToPage,PixelSize=1400,HLRandWFViewsFileType=ImageFileType.PNG};
 o.SetViewsAndSheets(new List<ElementId>{All<View3D>(d).Single(v=>v.Name=="AB36").Id});d.ExportImage(o);
 File.WriteAllText(P("result.txt"),"PASS");
 }catch(Exception ex){File.WriteAllText(P("result.txt"),"FAIL "+ex);}
 finally{if(d!=null&&d.IsValidObject&&!d.IsModifiable)d.Close(false);}
 }}
