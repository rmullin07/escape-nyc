# A quick picture of a mesh without Unreal, to check its shape: view_obj.ps1 -Name flatiron -Views '30,8,1.0;210,20,0.6,80' [-Folder Landmarks]
# Each view: compass turn, height angle, zoom (1 = whole thing in the picture), height in metres looked at. Sheet: Saved\Compare\lm_<name>.png
param([string]$Name, [string]$Views = '35,6,1;215,6,1', [string]$Folder = 'Landmarks', [int]$W = 700, [int]$H = 1000)
$r = Split-Path (Split-Path $PSScriptRoot)
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Collections.Generic; using System.Drawing; using System.Drawing.Imaging; using System.Globalization; using System.IO; using System.Runtime.InteropServices;
public class Ov {
 static Dictionary<string,int> col = new Dictionary<string,int>{{"limestone",0xC9BFA9},{"terracotta",0xD2C6AC},{"whitebrick",0xD6D3CB},{"darkbrick",0x55565A},{"blackstone",0x35343A},{"spandrel",0x8D8F90},{"chrome",0xCFD6DC},{"steel",0xA9B0B6},{"window",0x2E3D4C},{"shop",0x3A4A55},{"curtain",0x6F93AE},{"fin",0xA6BCC8},{"podium",0x878C90},{"crownwindow",0xFFE9A8},{"crownlight",0xFFF3D0},{"glow",0xFFE0A0},{"beacon",0xFF5040},{"granite",0x6B6762},{"bronze",0x5C4A33},{"roof",0x5A5A58},{"dark",0x222222},{"sash",0x3B4A3E},{"copper",0x6FA08C},{"bridgestone",0xA89B86},{"bridgetan",0xB49A78},{"bridgeroad",0x4A4A4C},{"bridgewood",0x8A6F50},{"bridgecable",0x9AA0A4},{"bridgeblue",0x5F7F9C},{"bridgegrey",0x8E9490},{"flame",0xE8C050},{"concrete",0xB9B2A4},{"whiteconcrete",0xE0DED8}};
 public static void Draw(string obj, string outp, double[][] views, int W, int H) {
  var v = new List<double[]>(); var tri = new List<int[]>(); int c = 0x999999; double top = 0, wide = 0;
  foreach (var l in File.ReadLines(obj)) { var p = l.Split(' ');
   if (p[0] == "v") { var q = new double[]{double.Parse(p[1],CultureInfo.InvariantCulture)/100,double.Parse(p[2],CultureInfo.InvariantCulture)/100,double.Parse(p[3],CultureInfo.InvariantCulture)/100}; v.Add(q); top = Math.Max(top,q[2]); wide = Math.Max(wide, Math.Sqrt(q[0]*q[0]+q[1]*q[1])); }
   else if (p[0] == "usemtl") { var k = p[1].Replace("lm_",""); if (!col.TryGetValue(k, out c)) c = 0xFF00FF; }
   else if (p[0] == "f") for (int i = 2; i < p.Length-1; i++) tri.Add(new int[]{int.Parse(p[1].Split('/')[0])-1,int.Parse(p[i].Split('/')[0])-1,int.Parse(p[i+1].Split('/')[0])-1,c}); }
  var sheet = new Bitmap(W*views.Length, H); 
  for (int n = 0; n < views.Length; n++) { double a = views[n][0]*Math.PI/180, e = views[n][1]*Math.PI/180, z = views[n][2], mid = views[n].Length > 3 ? views[n][3] : top/2; int S = 2, w = W*S, h = H*S;
   double sc = Math.Min(h/(top*1.06), w/(wide*2.1))*z; var zb = new double[w*h]; var im = new int[w*h]; for (int i = 0; i < w*h; i++) { zb[i] = -1e9; im[i] = 0xBFD4E6; }
   double ca = Math.Cos(a), sa = Math.Sin(a), ce = Math.Cos(e), se = Math.Sin(e); var P = new double[v.Count][];
   for (int i = 0; i < v.Count; i++) { var q = v[i]; double x = -q[0]*sa+q[1]*ca, d = q[0]*ca+q[1]*sa, y = q[2]-mid; P[i] = new double[]{w/2+x*sc, h/2-(y*ce-d*se)*sc, d*ce+y*se}; }
   double lx = Math.Cos(a+.8)*.75, ly = Math.Sin(a+.8)*.75, lz = .62;
   foreach (var t in tri) { var A = v[t[0]]; var B = v[t[1]]; var C = v[t[2]]; double ux=B[0]-A[0],uy=B[1]-A[1],uz=B[2]-A[2],vx=C[0]-A[0],vy=C[1]-A[1],vz=C[2]-A[2];
    double nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx,nl=Math.Sqrt(nx*nx+ny*ny+nz*nz); if (nl<1e-12) continue; nx/=nl;ny/=nl;nz/=nl;
    double face = nx*ca*ce+ny*sa*ce+nz*se; double dl = Math.Max(0,nx*lx+ny*ly+nz*lz); double s = .38+.72*dl; int cc = t[3]; if (face < 0) { s = 0; cc = 0; }   // back faces are left out, as the game does
    if (face <= 0) continue; int rgb = (Math.Min(255,(int)(((cc>>16)&255)*s))<<16)|(Math.Min(255,(int)(((cc>>8)&255)*s))<<8)|Math.Min(255,(int)((cc&255)*s));
    var p = P[t[0]]; var q = P[t[1]]; var r = P[t[2]]; double ar=(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]); if (Math.Abs(ar)<1e-9) continue;
    int x0=Math.Max(0,(int)Math.Min(p[0],Math.Min(q[0],r[0]))),x1=Math.Min(w-1,(int)Math.Max(p[0],Math.Max(q[0],r[0]))+1),y0=Math.Max(0,(int)Math.Min(p[1],Math.Min(q[1],r[1]))),y1=Math.Min(h-1,(int)Math.Max(p[1],Math.Max(q[1],r[1]))+1);
    for (int y=y0;y<=y1;y++) for (int x=x0;x<=x1;x++) { double px=x+.5,py=y+.5; double b0=((q[0]-px)*(r[1]-py)-(q[1]-py)*(r[0]-px))/ar,b1=((r[0]-px)*(p[1]-py)-(r[1]-py)*(p[0]-px))/ar,b2=1-b0-b1; if (b0<0||b1<0||b2<0) continue; double d=b0*p[2]+b1*q[2]+b2*r[2]; int k=y*w+x; if (d>zb[k]) { zb[k]=d; im[k]=rgb; } } }
   for (int y=0;y<H;y++) for (int x=0;x<W;x++) { int R=0,G=0,B2=0; for (int j=0;j<S;j++) for (int i=0;i<S;i++) { int k=im[(y*S+j)*w+x*S+i]; R+=(k>>16)&255;G+=(k>>8)&255;B2+=k&255; } sheet.SetPixel(n*W+x,y,Color.FromArgb(R/4,G/4,B2/4)); } }
  sheet.Save(outp, ImageFormat.Png); } }
'@
$v = [double[][]]@($Views -split ';' | ForEach-Object { , [double[]]($_ -split ',') })
[Ov]::Draw("$r\SourceAssets\$Folder\$Name.obj", "$r\Saved\Compare\lm_$Name.png", $v, $W, $H); "Saved\Compare\lm_$Name.png"
