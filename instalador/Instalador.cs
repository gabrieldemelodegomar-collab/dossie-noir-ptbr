// Instalador do Dossiê Noir PT-BR para L.A. Noire (Steam, build 2382).
// Compila com o csc do .NET Framework 4 que já vem no Windows: veja compilar.ps1.
// C# 5 de propósito (é a versão que esse csc aceita).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("Instalador Dossiê Noir PT-BR")]
[assembly: System.Reflection.AssemblyProduct("Dossiê Noir PT-BR")]
[assembly: System.Reflection.AssemblyVersion("0.4.1.0")]

namespace DossieNoir
{
    class Entrada { public int I; public uint Hash; public uint S1, S2, S3; public string Dados; }

    class Arquivo
    {
        public string Alvo, Tipo, OriginalAssinatura, NovoSha256;
        public long OriginalTamanho, NovoTamanho;
        public List<Entrada> Entradas = new List<Entrada>();
    }

    class Manifesto
    {
        public string Nome, Versao, Jogo, Uso, IdiomaLauncher;
        public int SteamAppId;
        public List<Arquivo> Arquivos = new List<Arquivo>();

        static long L(object o) { return Convert.ToInt64(o); }
        static string S(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? v.ToString() : ""; }

        public static Manifesto Ler(string path)
        {
            var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
            var d = (Dictionary<string, object>)js.DeserializeObject(File.ReadAllText(path, Encoding.UTF8));
            var m = new Manifesto { Nome = S(d, "nome"), Versao = S(d, "versao"), Jogo = S(d, "jogo"), Uso = S(d, "uso"),
                                    IdiomaLauncher = S(d, "idioma_launcher"), SteamAppId = (int)L(d["steam_appid"]) };
            foreach (Dictionary<string, object> a in (object[])d["arquivos"])
            {
                var arq = new Arquivo { Alvo = S(a, "alvo"), Tipo = S(a, "tipo"), OriginalAssinatura = S(a, "original_assinatura"),
                                        NovoSha256 = S(a, "novo_sha256"), OriginalTamanho = L(a["original_tamanho"]), NovoTamanho = L(a["novo_tamanho"]) };
                foreach (Dictionary<string, object> e in (object[])a["entradas"])
                {
                    var en = new Entrada { I = (int)L(e["i"]), Dados = S(e, "dados") };
                    if (arq.Tipo == "big")
                    {
                        en.Hash = (uint)L(e["hash"]); en.S1 = (uint)L(e["s1"]); en.S2 = (uint)L(e["s2"]); en.S3 = (uint)L(e["s3"]);
                    }
                    arq.Entradas.Add(en);
                }
                m.Arquivos.Add(arq);
            }
            return m;
        }
    }

    // Grava num arquivo e calcula o SHA-256 do que foi gravado ao mesmo tempo.
    class Saida : IDisposable
    {
        readonly FileStream fs; readonly SHA256 sha = SHA256.Create();
        public long Pos;
        public Saida(string path) { fs = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 22); }
        public void Write(byte[] b, int n) { if (n <= 0) return; fs.Write(b, 0, n); sha.TransformBlock(b, 0, n, null, 0); Pos += n; }
        public void Write(byte[] b) { Write(b, b.Length); }
        public string Fechar()
        {
            sha.TransformFinalBlock(new byte[0], 0, 0); fs.Flush(true); fs.Close();
            return BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
        }
        public void Dispose() { fs.Dispose(); sha.Dispose(); }
    }

    static class Pacotes
    {
        const int MB = 1 << 20;
        static readonly byte[] buf = new byte[4 * MB];

        // Mesma conta do montar_pacote.py: tamanho + SHA-256 dos 16 MB iniciais e finais.
        public static string Assinatura(string path)
        {
            using (var sha = SHA256.Create())
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read))
            {
                long size = f.Length;
                sha.TransformBlock(BitConverter.GetBytes((ulong)size), 0, 8, null, 0);
                var a = Ler(f, 0, (int)Math.Min(16L * MB, size)); sha.TransformBlock(a, 0, a.Length, null, 0);
                long ini = Math.Max(0, size - 16L * MB);
                var b = Ler(f, ini, (int)Math.Min(16L * MB, size - ini)); sha.TransformFinalBlock(b, 0, b.Length);
                return BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
            }
        }

        static byte[] Ler(FileStream f, long off, int n)
        {
            var r = new byte[n]; f.Seek(off, SeekOrigin.Begin); int t = 0;
            while (t < n) { int k = f.Read(r, t, n - t); if (k <= 0) throw new IOException("arquivo terminou antes do esperado"); t += k; }
            return r;
        }

        static void Copiar(FileStream f, long off, long n, Saida o)
        {
            f.Seek(off, SeekOrigin.Begin);
            while (n > 0)
            {
                int k = f.Read(buf, 0, (int)Math.Min(buf.Length, n));
                if (k <= 0) throw new IOException("arquivo terminou antes do esperado");
                o.Write(buf, k); n -= k;
            }
        }

        // .big.pc: entradas na ordem, cada uma alinhada em 16 bytes; tabela no fim.
        public static string RefazerBig(string orig, string dst, Arquivo a, string pacote, Action<double> prog)
        {
            var rep = a.Entradas.ToDictionary(e => e.I);
            using (var f = new FileStream(orig, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 22))
            using (var o = new Saida(dst))
            {
                long fend = f.Length;
                uint back = BitConverter.ToUInt32(Ler(f, fend - 4, 4), 0);
                long tstart = fend - back;
                var cab = Ler(f, tstart, 8);
                if (BitConverter.ToUInt32(cab, 0) != 3) throw new Exception("formato de .big.pc desconhecido");
                int n = (int)BitConverter.ToUInt32(cab, 4);
                var tab = Ler(f, tstart + 8, n * 20);
                var nova = new byte[8 + n * 20 + 4];
                Array.Copy(cab, nova, 8);
                for (int i = 0; i < n; i++)
                {
                    int p = i * 20;
                    uint h = BitConverter.ToUInt32(tab, p);
                    long off = (long)BitConverter.ToUInt32(tab, p + 4) << 4;
                    uint s1 = BitConverter.ToUInt32(tab, p + 8), s2 = BitConverter.ToUInt32(tab, p + 12), s3 = BitConverter.ToUInt32(tab, p + 16);
                    long disk = s3 != 0 ? s3 : (long)s1 + s2;
                    long nxt = i + 1 < n ? (long)BitConverter.ToUInt32(tab, p + 24) << 4 : tstart;
                    long pos = o.Pos;
                    Entrada e;
                    if (rep.TryGetValue(i, out e))
                    {
                        if (e.Hash != h) throw new Exception("entrada " + i + " não confere com o pacote");
                        o.Write(File.ReadAllBytes(Path.Combine(pacote, e.Dados)));
                        s1 = e.S1; s2 = e.S2; s3 = e.S3;
                    }
                    else Copiar(f, off, disk, o);
                    Copiar(f, off + disk, nxt - off - disk, o);
                    if (nxt != tstart) { int pad = (int)((16 - o.Pos % 16) % 16); var x = new byte[pad]; for (int k = 0; k < pad; k++) x[k] = (byte)'X'; o.Write(x); }
                    int q = 8 + i * 20;
                    BitConverter.GetBytes(h).CopyTo(nova, q); BitConverter.GetBytes((uint)(pos >> 4)).CopyTo(nova, q + 4);
                    BitConverter.GetBytes(s1).CopyTo(nova, q + 8); BitConverter.GetBytes(s2).CopyTo(nova, q + 12); BitConverter.GetBytes(s3).CopyTo(nova, q + 16);
                    if ((i & 255) == 0) prog((double)off / fend);
                }
                BitConverter.GetBytes((uint)(nova.Length)).CopyTo(nova, nova.Length - 4);
                o.Write(nova);
                return o.Fechar();
            }
        }

        // out.wad.pc: cabeçalho + tabela (hash, offset, tamanho), dados, nomes no fim.
        public static string RefazerWad(string orig, string dst, Arquivo a, string pacote, Action<double> prog)
        {
            var rep = a.Entradas.ToDictionary(e => e.I);
            using (var f = new FileStream(orig, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 22))
            using (var o = new Saida(dst))
            {
                var c = Ler(f, 0, 8);
                if (Encoding.ASCII.GetString(c, 0, 4) != "WAD\u0001") throw new Exception("out.wad.pc desconhecido");
                int n = (int)BitConverter.ToUInt32(c, 4);
                var tab = Ler(f, 8, n * 12);
                var offs = new long[n]; var sizes = new long[n];
                for (int i = 0; i < n; i++) { offs[i] = BitConverter.ToUInt32(tab, i * 12 + 4); sizes[i] = BitConverter.ToUInt32(tab, i * 12 + 8); }
                long first = offs.Min(), nstart = Enumerable.Range(0, n).Max(i => offs[i] + sizes[i]);
                var ordem = Enumerable.Range(0, n).OrderBy(i => offs[i]).ToArray();
                var novoTam = new long[n];
                for (int i = 0; i < n; i++) novoTam[i] = rep.ContainsKey(i) ? new FileInfo(Path.Combine(pacote, rep[i].Dados)).Length : sizes[i];
                var head = Ler(f, 0, (int)first);
                long cur = first, prev = first;
                foreach (int i in ordem)
                {
                    cur += offs[i] - prev;
                    BitConverter.GetBytes((uint)cur).CopyTo(head, 8 + i * 12 + 4);
                    BitConverter.GetBytes((uint)novoTam[i]).CopyTo(head, 8 + i * 12 + 8);
                    cur += novoTam[i]; prev = offs[i] + sizes[i];
                }
                o.Write(head);
                prev = first; int k = 0;
                foreach (int i in ordem)
                {
                    Copiar(f, prev, offs[i] - prev, o);
                    if (rep.ContainsKey(i)) o.Write(File.ReadAllBytes(Path.Combine(pacote, rep[i].Dados)));
                    else Copiar(f, offs[i], sizes[i], o);
                    prev = offs[i] + sizes[i];
                    if ((k++ & 255) == 0) prog((double)prev / f.Length);
                }
                Copiar(f, nstart, f.Length - nstart, o);
                return o.Fechar();
            }
        }
    }

    static class Jogo
    {
        public const string Exe = "LANoire.exe";

        static bool Valido(string pasta)
        {
            return !string.IsNullOrEmpty(pasta) && File.Exists(Path.Combine(pasta, Exe)) && Directory.Exists(Path.Combine(pasta, "final", "pc"));
        }

        static string Reg(RegistryHive hive, RegistryView view, string chave, string valor)
        {
            try
            {
                using (var b = RegistryKey.OpenBaseKey(hive, view))
                using (var k = b.OpenSubKey(chave))
                    return k == null ? null : k.GetValue(valor) as string;
            }
            catch { return null; }
        }

        public static IEnumerable<string> Bibliotecas()
        {
            var steam = new List<string>();
            foreach (var v in new[] {
                Reg(RegistryHive.CurrentUser, RegistryView.Default, @"Software\Valve\Steam", "SteamPath"),
                Reg(RegistryHive.LocalMachine, RegistryView.Registry32, @"SOFTWARE\Valve\Steam", "InstallPath"),
                Reg(RegistryHive.LocalMachine, RegistryView.Registry64, @"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath") })
                if (!string.IsNullOrEmpty(v)) steam.Add(v.Replace('/', '\\'));
            var libs = new List<string>(steam);
            foreach (var s in steam)
            {
                var vdf = Path.Combine(s, "steamapps", "libraryfolders.vdf");
                if (!File.Exists(vdf)) continue;
                foreach (Match m in Regex.Matches(File.ReadAllText(vdf), "\"path\"\\s+\"([^\"]+)\""))
                    libs.Add(m.Groups[1].Value.Replace("\\\\", "\\"));
            }
            return libs.Distinct(StringComparer.OrdinalIgnoreCase);
        }

        public static string Procurar(Action<string> log)
        {
            foreach (var lib in Bibliotecas())
            {
                var p = Path.Combine(lib, "steamapps", "common", "L.A.Noire");
                if (Valido(p)) return p;
            }
            foreach (var view in new[] { RegistryView.Registry64, RegistryView.Registry32 })
            {
                var p = Reg(RegistryHive.LocalMachine, view, @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 110800", "InstallLocation");
                if (Valido(p)) return p;
            }
            log("Não achei pela Steam. Procurando nos discos...");
            foreach (var d in DriveInfo.GetDrives().Where(x => x.DriveType == DriveType.Fixed && x.IsReady))
            {
                foreach (var rel in new[] { @"SteamLibrary\steamapps\common\L.A.Noire", @"Steam\steamapps\common\L.A.Noire",
                                            @"Program Files (x86)\Steam\steamapps\common\L.A.Noire", @"Program Files\Steam\steamapps\common\L.A.Noire",
                                            @"Games\SteamLibrary\steamapps\common\L.A.Noire", @"Jogos\SteamLibrary\steamapps\common\L.A.Noire" })
                {
                    var p = Path.Combine(d.RootDirectory.FullName, rel);
                    if (Valido(p)) return p;
                }
                var achado = Busca(d.RootDirectory.FullName, 4);
                if (achado != null) return achado;
            }
            return null;
        }

        static string Busca(string pasta, int nivel)
        {
            if (Valido(pasta)) return pasta;
            if (nivel == 0) return null;
            string[] subs;
            try { subs = Directory.GetDirectories(pasta); } catch { return null; }
            foreach (var s in subs)
            {
                var n = Path.GetFileName(s);
                if (n.StartsWith("$") || n.Equals("Windows", StringComparison.OrdinalIgnoreCase) || n.Equals("ProgramData", StringComparison.OrdinalIgnoreCase)) continue;
                var r = Busca(s, nivel - 1);
                if (r != null) return r;
            }
            return null;
        }

        public static bool Aberto()
        {
            return Process.GetProcessesByName("LANoire").Length > 0 || Process.GetProcessesByName("PlayLAN").Length > 0;
        }
    }

    class Janela : Form
    {
        readonly string pacote;
        Manifesto man;
        string jogo;
        bool ocupado;
        readonly Label lblJogo = new Label(), lblAviso = new Label();
        readonly Button btnInstalar = new Button(), btnDesinstalar = new Button(), btnPasta = new Button();
        readonly CheckBox chkAtalho = new CheckBox();
        readonly ProgressBar barra = new ProgressBar();
        readonly TextBox log = new TextBox();

        static readonly Color Fundo = ColorTranslator.FromHtml("#1A1410");
        static readonly Color Papel = ColorTranslator.FromHtml("#E6DBC1");
        static readonly Color Manila = ColorTranslator.FromHtml("#CDB27A");
        static readonly Color Tinta = ColorTranslator.FromHtml("#221C18");
        static readonly Color Ouro = ColorTranslator.FromHtml("#E2B867");
        static readonly Color Carimbo = ColorTranslator.FromHtml("#A3201C");

        public Janela()
        {
            pacote = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pacote");
            Text = "Dossiê Noir PT-BR · Instalador";
            ClientSize = new Size(820, 653);
            AutoScaleMode = AutoScaleMode.Dpi;
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Fundo;
            ForeColor = Papel;
            Font = new Font("Segoe UI", 10f);
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);

            var pasta = new Panel { Bounds = new Rectangle(24, 22, 772, 198), BackColor = Manila };
            var foto = new PictureBox {
                Bounds = new Rectangle(522, 17, 233, 163),
                SizeMode = PictureBoxSizeMode.Zoom,
                BackColor = Tinta,
                Image = Imagem("DossieNoir.Microfone")
            };
            var logo = new PictureBox {
                Bounds = new Rectangle(16, 20, 80, 80),
                SizeMode = PictureBoxSizeMode.Zoom,
                Image = Imagem("DossieNoir.Logo")
            };
            pasta.Controls.AddRange(new Control[] {
                foto, logo,
                Rotulo("DOSSIÊ NOIR PT-BR", 111, 22, 380, 29, new Font("Consolas", 12f, FontStyle.Bold), Tinta),
                Rotulo("L.A. Noire em\nportuguês.", 108, 52, 403, 100, new Font("Georgia", 28f), Tinta),
                Rotulo("STEAM PARA WINDOWS  ·  EDIÇÃO PILOTO", 111, 163, 397, 23, new Font("Consolas", 10f, FontStyle.Bold), Tinta)
            });

            var tituloJogo = Rotulo("PASTA DO JOGO", 26, 240, 200, 21, new Font("Consolas", 10f, FontStyle.Bold), Ouro);
            lblJogo.SetBounds(26, 267, 567, 44);
            lblJogo.AutoEllipsis = true;
            lblJogo.Text = "Procurando a instalação da Steam…";
            Botao(btnPasta, "Escolher pasta", 618, 268, 176);
            btnPasta.Click += delegate { EscolherPasta(); };

            lblAviso.SetBounds(26, 321, 768, 31);
            lblAviso.ForeColor = Ouro;
            chkAtalho.Text = "Criar atalho para jogar em PT-BR e receber atualizações do mod";
            chkAtalho.SetBounds(25, 357, 760, 27);
            chkAtalho.Checked = true;
            Botao(btnInstalar, "INSTALAR O MOD", 26, 398, 257);
            btnInstalar.BackColor = Carimbo;
            btnInstalar.ForeColor = Color.White;
            btnInstalar.Click += delegate { Rodar(Instalar); };
            Botao(btnDesinstalar, "Restaurar originais", 296, 398, 215);
            btnDesinstalar.Click += delegate { Rodar(Desinstalar); };
            btnInstalar.Enabled = btnDesinstalar.Enabled = false;

            var tituloRegistro = Rotulo("REGISTRO DA INSTALAÇÃO", 26, 464, 450, 23, new Font("Consolas", 10f, FontStyle.Bold), Ouro);
            barra.SetBounds(26, 493, 768, 12);
            barra.AccessibleName = "Progresso da instalação";
            log.SetBounds(26, 519, 768, 108);
            log.Multiline = true;
            log.ReadOnly = true;
            log.ScrollBars = ScrollBars.Vertical;
            log.BackColor = ColorTranslator.FromHtml("#100C09");
            log.ForeColor = Papel;
            log.BorderStyle = BorderStyle.FixedSingle;
            log.Font = new Font("Consolas", 9.5f);
            log.AccessibleName = "Registro da instalação";
            Controls.AddRange(new Control[] { pasta, tituloJogo, lblJogo, btnPasta, lblAviso, chkAtalho,
                                               btnInstalar, btnDesinstalar, tituloRegistro, barra, log });
            FormClosing += delegate(object sender, FormClosingEventArgs e) {
                if (!ocupado) return;
                e.Cancel = true;
                MessageBox.Show(this, "Aguarde o fim da operação para fechar o instalador.", Text);
            };
            Shown += delegate { Iniciar(); };
        }

        static Label Rotulo(string texto, int x, int y, int w, int h, Font fonte, Color cor)
        {
            return new Label { Text = texto, Bounds = new Rectangle(x, y, w, h),
                               Font = fonte, ForeColor = cor, BackColor = Color.Transparent };
        }

        static Image Imagem(string nome)
        {
            using (var recurso = typeof(Janela).Assembly.GetManifestResourceStream(nome))
            using (var imagem = Image.FromStream(recurso))
                return new Bitmap(imagem);
        }

        void Botao(Button b, string t, int x, int y, int w)
        {
            b.Text = t;
            b.SetBounds(x, y, w, 40);
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderColor = Ouro;
            b.BackColor = ColorTranslator.FromHtml("#34251A");
            b.ForeColor = Papel;
            b.Cursor = Cursors.Hand;
        }

        void Log(string s)
        {
            if (InvokeRequired) { BeginInvoke(new Action<string>(Log), s); return; }
            log.AppendText(s + Environment.NewLine);
        }

        void Progresso(double v)
        {
            if (InvokeRequired) { BeginInvoke(new Action<double>(Progresso), v); return; }
            barra.Value = Math.Max(0, Math.Min(1000, (int)(v * 1000)));
        }

        void Iniciar()
        {
            barra.Maximum = 1000;
            var mpath = Path.Combine(pacote, "manifesto.json");
            if (!File.Exists(mpath))
            {
                Log("Para instalar o mod, extraia o ZIP do piloto inteiro. A pasta 'pacote' deve ficar ao lado de Instalar.exe.");
                Log("Extraia o arquivo baixado inteiro e rode o Instalar.exe de dentro da pasta.");
                btnInstalar.Enabled = false;
            }
            else
            {
                try
                {
                    var manifesto = Manifesto.Ler(mpath);
                    Instalacao.Verificar(manifesto, pacote);
                    man = manifesto;
                    Log(man.Nome + " · " + man.Versao + " · " + man.Arquivos.Count + " arquivos do jogo");
                    lblAviso.Text = string.Equals(man.Uso, "publico", StringComparison.OrdinalIgnoreCase)
                        ? "Piloto público · Dublagem em revisão."
                        : "Uso pessoal · Legendas, fontes, títulos e dublagem parcial.";
                }
                catch (Exception erro) { Log("Pacote inválido: " + erro.Message); }
            }
            new Thread(() =>
            {
                var p = Jogo.Procurar(Log);
                if (!IsDisposed) BeginInvoke(new Action(() => { if (jogo == null) DefinirJogo(p); }));
            }) { IsBackground = true }.Start();
        }

        void DefinirJogo(string p)
        {
            jogo = p;
            btnInstalar.Enabled = p != null && man != null;
            btnDesinstalar.Enabled = false;
            if (p == null) { lblJogo.Text = "Não achei o L.A. Noire. Clique em \"Escolher pasta\" e aponte a pasta onde está o LANoire.exe."; return; }
            lblJogo.Text = "Jogo encontrado:\n" + p;
            Log("Jogo: " + p);
            btnDesinstalar.Enabled = File.Exists(Path.Combine(PastaBackup(), "instalado.json"));
        }

        void EscolherPasta()
        {
            using (var d = new FolderBrowserDialog { Description = "Escolha a pasta do L.A. Noire (onde fica o LANoire.exe)" })
            {
                if (d.ShowDialog(this) != DialogResult.OK) return;
                if (!File.Exists(Path.Combine(d.SelectedPath, Jogo.Exe))) { MessageBox.Show(this, "Não há LANoire.exe nessa pasta.", Text); return; }
                DefinirJogo(d.SelectedPath);
            }
        }

        string PastaBackup() { return Instalacao.PastaBackup(jogo); }

        void Rodar(Action acao)
        {
            if (jogo == null) { MessageBox.Show(this, "Escolha a pasta do jogo primeiro.", Text); return; }
            if (Jogo.Aberto()) { MessageBox.Show(this, "Feche o L.A. Noire antes de continuar.", Text); return; }
            ocupado = true;
            Progresso(0);
            btnInstalar.Enabled = btnDesinstalar.Enabled = btnPasta.Enabled = chkAtalho.Enabled = false;
            new Thread(() =>
            {
                try { acao(); }
                catch (Exception ex) { Log("ERRO: " + ex.Message); BeginInvoke(new Action(() => MessageBox.Show(this, ex.Message, "Erro", MessageBoxButtons.OK, MessageBoxIcon.Error))); }
                finally
                {
                    BeginInvoke(new Action(() =>
                    {
                        ocupado = false;
                        btnInstalar.Enabled = man != null;
                        btnPasta.Enabled = chkAtalho.Enabled = true;
                        btnDesinstalar.Enabled = File.Exists(Path.Combine(PastaBackup(), "instalado.json"));
                    }));
                }
            }) { IsBackground = true }.Start();
        }

        void Instalar()
        {
            Instalacao.Aplicar(jogo, pacote, man, Log, Progresso);
            if (chkAtalho.Checked)
            {
                try { InstalarInicializador(); CriarAtalho(); }
                catch (Exception e) { Log("O mod foi instalado. O atalho não pôde ser criado: " + e.Message); }
            }
            Log("Instalação concluída. Os originais estão em " + PastaBackup());
            Log("Use o atalho L.A. Noire PT-BR para jogar e receber patches.");
        }

        void Desinstalar()
        {
            Instalacao.Restaurar(jogo, Log);
            var launcher = Path.Combine(jogo, Atualizador.Executavel);
            var atalho = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "L.A. Noire PT-BR.lnk");
            try
            {
                File.Delete(launcher);
                if (File.Exists(atalho))
                {
                    dynamic ws = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                    dynamic lnk = ws.CreateShortcut(atalho);
                    if (string.Equals((string)lnk.TargetPath, launcher, StringComparison.OrdinalIgnoreCase)) File.Delete(atalho);
                }
            }
            catch (Exception e) { Log("Originais restaurados. Não foi possível remover o inicializador ou o atalho: " + e.Message); }
            Log("Arquivos originais restaurados.");
        }

        void InstalarInicializador()
        {
            var alvo = Path.Combine(jogo, Atualizador.Executavel);
            var temporario = alvo + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                using (var recurso = typeof(Janela).Assembly.GetManifestResourceStream("DossieNoir.Inicializador"))
                using (var saida = new FileStream(temporario, FileMode.CreateNew))
                    recurso.CopyTo(saida);
                if (File.Exists(alvo)) File.Replace(temporario, alvo, null);
                else File.Move(temporario, alvo);
            }
            finally { File.Delete(temporario); }
        }

        void CriarAtalho()
        {
            var desk = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            var shell = Type.GetTypeFromProgID("WScript.Shell");
            dynamic ws = Activator.CreateInstance(shell);
            dynamic lnk = ws.CreateShortcut(Path.Combine(desk, "L.A. Noire PT-BR.lnk"));
            lnk.TargetPath = Path.Combine(jogo, Atualizador.Executavel);
            lnk.Arguments = "";
            lnk.WorkingDirectory = jogo;
            lnk.IconLocation = Path.Combine(jogo, Jogo.Exe) + ",0";
            lnk.Description = "L.A. Noire com o Dossiê Noir PT-BR";
            lnk.Save();
            Log("Atalho \"L.A. Noire PT-BR\" criado na área de trabalho.");
        }

        // Teste sem janela: Instalar.exe --conferir <pasta com os originais> <pasta de saída>
        // monta cada arquivo do pacote a partir dos originais e confere o SHA-256.
        static int Conferir(string limpos, string saida)
        {
            var pac = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pacote");
            var m = Manifesto.Ler(Path.Combine(pac, "manifesto.json"));
            Instalacao.Verificar(m, pac);
            int erros = 0;
            if (Path.GetFullPath(limpos).TrimEnd(Path.DirectorySeparatorChar).Equals(Path.GetFullPath(saida).TrimEnd(Path.DirectorySeparatorChar), StringComparison.OrdinalIgnoreCase))
                throw new IOException("Escolha uma pasta de saída diferente da pasta dos originais.");
            Directory.CreateDirectory(saida);
            foreach (var a in m.Arquivos)
            {
                var nome = Path.GetFileName(a.Alvo);
                var orig = Path.Combine(limpos, nome);
                if (!File.Exists(orig))
                {
                    Console.Error.WriteLine("Original ausente: " + nome);
                    erros++;
                    continue;
                }
                var assin = Pacotes.Assinatura(orig) == a.OriginalAssinatura;
                var dst = Path.Combine(saida, nome);
                var sw = Stopwatch.StartNew();
                var sha = a.Tipo == "wad" ? Pacotes.RefazerWad(orig, dst, a, pac, v => { }) : Pacotes.RefazerBig(orig, dst, a, pac, v => { });
                bool ok = assin && sha == a.NovoSha256;
                if (!ok) erros++;
                Console.WriteLine("{0,-28} assinatura {1}  montado {2}  {3:0.0}s", nome, assin ? "ok" : "ERRO", sha == a.NovoSha256 ? "ok" : "ERRO", sw.Elapsed.TotalSeconds);
            }
            return erros;
        }

        // Teste sem janela numa COPIA do jogo: Instalar.exe --testar <pasta do jogo copiada>
        // instala (com backup), confere o SHA-256 de cada arquivo instalado, restaura e confere a assinatura do original.
        static int Testar(string jogo)
        {
            var pac = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pacote");
            var m = Manifesto.Ler(Path.Combine(pac, "manifesto.json"));
            int erros = 0; var sw = Stopwatch.StartNew();
            Console.WriteLine("== instalar ({0} {1})", m.Nome, m.Versao);
            Instalacao.Aplicar(jogo, pac, m, t => Console.WriteLine("  " + t), v => { });
            Console.WriteLine("   instalado em {0:0}s", sw.Elapsed.TotalSeconds);
            foreach (var a in m.Arquivos)
            {
                var alvo = Path.Combine(jogo, "final", "pc", Instalacao.NomeAlvo(a.Alvo));
                string sha; using (var f = File.OpenRead(alvo)) using (var h = System.Security.Cryptography.SHA256.Create())
                    sha = BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
                bool ok = sha == a.NovoSha256.ToLowerInvariant(); if (!ok) erros++;
                Console.WriteLine("   {0,-28} instalado {1}", Path.GetFileName(alvo), ok ? "ok" : "ERRO");
            }
            Console.WriteLine("   backup: {0}", File.Exists(Path.Combine(Instalacao.PastaBackup(jogo), "instalado.json")) ? "ok" : "ERRO");
            Console.WriteLine("== restaurar"); sw.Restart();
            Instalacao.Restaurar(jogo, t => Console.WriteLine("  " + t));
            Console.WriteLine("   restaurado em {0:0}s", sw.Elapsed.TotalSeconds);
            foreach (var a in m.Arquivos)
            {
                var alvo = Path.Combine(jogo, "final", "pc", Instalacao.NomeAlvo(a.Alvo));
                bool ok = new FileInfo(alvo).Length == a.OriginalTamanho && Pacotes.Assinatura(alvo) == a.OriginalAssinatura; if (!ok) erros++;
                Console.WriteLine("   {0,-28} original {1}", Path.GetFileName(alvo), ok ? "ok" : "ERRO");
            }
            Console.WriteLine(erros == 0 ? "TESTE OK" : "TESTE COM " + erros + " ERRO(S)");
            return erros;
        }

        [STAThread]
        static int Main(string[] args)
        {
            if (args.Length == 3 && args[0] == "--conferir") return Conferir(args[1], args[2]);
            if (args.Length == 2 && args[0] == "--testar") return Testar(args[1]);
            using (var unico = new Mutex(false, Atualizador.MutexNome))
            {
                if (!unico.WaitOne(0)) { MessageBox.Show("O instalador do Dossiê Noir já está aberto."); return 1; }
                try
                {
                    Application.EnableVisualStyles();
                    Application.SetCompatibleTextRenderingDefault(false);
                    Application.Run(new Janela());
                    return 0;
                }
                finally { unico.ReleaseMutex(); }
            }
        }

    }
}
