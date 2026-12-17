using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
public class Editor:Form{
 public TextBox code=new TextBox();
 public Editor(string initial){
 Text="AutoBlocks Studio  /  Revit 2024";ClientSize=new Size(780,420);Font=new Font("Microsoft YaHei",10);StartPosition=FormStartPosition.CenterScreen;BackColor=Color.FromArgb(235,241,245);
 var label=new Label(){Text="代码块  /  长度单位：米     ·     A / B / C：−0.5 至 1     ·     x / y / z：项目坐标偏移",Bounds=new Rectangle(20,16,740,30)};Controls.Add(label);
 string[] samples={"Building(\r\n    floors=4, bays=5,\r\n    width=3*4, depth=8,\r\n    floor_height=3.6, roof_rise=1.5,\r\n    x=0, y=0, z=0\r\n)","Statue(height=5, shoulders=1.62, hem=1.44, plinth=0.65, x=12)","Bust(height=3.9, head_width=1.05, shoulders=2.1, plinth=1.9, x=16)","Sculpture(height=5.4, bend=0.85, radius=0.28, gap=1.6, x=21)"};
 code.Multiline=true;code.ScrollBars=ScrollBars.Vertical;code.Bounds=new Rectangle(20,101,740,220);code.Font=new Font("Consolas",13);code.BackColor=Color.FromArgb(19,37,53);code.ForeColor=Color.White;code.Text=initial??samples[0];Controls.Add(code);
 for(int i=0;i<4;i++){int k=i;Button b=Btn(new[]{"建筑 Building","人物 Statue","胸像 Bust","雕塑 Sculpture"}[i],20+i*185,50);b.Click+=(s,e)=>code.Text=samples[k];}
 Controls.Add(new Label(){Text=initial==null?"新建模式：运行后在当前项目创建一个常规模型。":"更新模式：运行后替换所选 Studio 模型的几何。",Bounds=new Rectangle(20,327,740,30)});
 Btn("打开代码",20,365).Click+=(s,e)=>{using(var d=new OpenFileDialog(){Filter="Block|*.block"})if(d.ShowDialog()==DialogResult.OK)code.Text=File.ReadAllText(d.FileName);};
 Btn("保存代码",205,365).Click+=(s,e)=>{using(var d=new SaveFileDialog(){Filter="Block|*.block"})if(d.ShowDialog()==DialogResult.OK)File.WriteAllText(d.FileName,code.Text);};
 Btn("取消",390,365).DialogResult=DialogResult.Cancel;var go=Btn(initial==null?"运行并新建":"运行并更新",575,365);go.BackColor=Color.Teal;go.ForeColor=Color.White;go.DialogResult=DialogResult.OK;}
 Button Btn(string t,int x,int y){var b=new Button(){Text=t,Bounds=new Rectangle(x,y,175,38),FlatStyle=FlatStyle.Flat};Controls.Add(b);return b;}
 public static void Main(){Application.EnableVisualStyles();using(var f=new Editor(null)){f.Shown+=(s,e)=>{using(var b=new Bitmap(f.Width,f.Height)){f.DrawToBitmap(b,new Rectangle(0,0,f.Width,f.Height));b.Save("editor.png",System.Drawing.Imaging.ImageFormat.Png);}f.Close();};Application.Run(f);}}
}

