using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Autodesk.Revit.Attributes;
[Transaction(TransactionMode.Manual)]
public class Studio:IExternalCommand{
 public Result Execute(ExternalCommandData command,ref string message,ElementSet elements){
 var ui=command.Application.ActiveUIDocument;var doc=ui.Document;
 if(doc.IsFamilyDocument||doc.IsReadOnly){message="请打开可编辑的项目";return Result.Failed;}
 var ids=ui.Selection.GetElementIds();DirectShape target=null;
 if(ids.Count>0){target=doc.GetElement(ids.First()) as DirectShape;if(ids.Count!=1||target==null||target.ApplicationId!="AutoBlocksStudio.v1"||target.Pinned){message="请清空选择，或仅选一个未固定的 Studio 模型";return Result.Failed;}}
 string work=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));Directory.CreateDirectory(work);
 try{
 var root=Path.GetDirectoryName(typeof(Studio).Assembly.Location);
 using(var form=new Editor(target==null?null:target.ApplicationDataId)){
 while(form.ShowDialog()==System.Windows.Forms.DialogResult.OK){
 string src=Path.Combine(work,"input.block"),dst=Path.Combine(work,"mesh.bin");
 File.WriteAllText(src,form.code.Text);
 var psi=new ProcessStartInfo(Path.GetFullPath(Path.Combine(root,@"..\..\.venv\Scripts\python.exe")),"\""+Path.Combine(root,"engine.py")+"\" \""+src+"\" \""+dst+"\""){UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true};
 using(var p=Process.Start(psi)){if(!p.WaitForExit(20000)){p.Kill();throw new Exception("Python timeout");}if(p.ExitCode!=0){TaskDialog.Show("AutoBlocks",p.StandardError.ReadToEnd());continue;}}
 using(var f=new BinaryReader(File.OpenRead(dst))){
 int n=f.ReadInt32(),m=f.ReadInt32();var v=new XYZ[n];
 for(int i=0;i<n;i++)v[i]=new XYZ(f.ReadDouble()/.3048,f.ReadDouble()/.3048,f.ReadDouble()/.3048);
 var b=new TessellatedShapeBuilder();b.OpenConnectedFaceSet(false);
 for(int i=0;i<m;i++)b.AddFace(new TessellatedFace(new List<XYZ>{v[f.ReadInt32()],v[f.ReadInt32()],v[f.ReadInt32()]},ElementId.InvalidElementId));
 b.CloseConnectedFaceSet();b.Target=TessellatedShapeBuilderTarget.Mesh;b.Fallback=TessellatedShapeBuilderFallback.Salvage;b.Build();
 var shapes=b.GetBuildResult().GetGeometricalObjects();if(shapes.Count==0)throw new Exception("Empty geometry");
 using(var tx=new Transaction(doc,"AutoBlocks Studio")){
 tx.Start();if(target==null){target=DirectShape.CreateElement(doc,new ElementId(BuiltInCategory.OST_GenericModel));target.ApplicationId="AutoBlocksStudio.v1";}
 target.ApplicationDataId=form.code.Text;target.Name="Studio "+form.code.Text.Split('(')[0].Trim();target.SetShape(shapes);
 if(tx.Commit()!=TransactionStatus.Committed)throw new Exception("Transaction failed");}
 ui.Selection.SetElementIds(new List<ElementId>{target.Id});ui.ShowElements(target.Id);return Result.Succeeded;}}
 return Result.Cancelled;}
 }catch(Exception e){message=e.Message;return Result.Failed;}
 finally{foreach(string name in new[]{"input.block","mesh.bin"})File.Delete(Path.Combine(work,name));Directory.Delete(work);}
 }}

