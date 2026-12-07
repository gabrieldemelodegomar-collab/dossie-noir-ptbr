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
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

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
        readonly Label lblJogo = new Label(), lblAviso = new Label();
        readonly Button btnInstalar = new Button(), btnDesinstalar = new Button(), btnPasta = new Button();
        readonly CheckBox chkAtalho = new CheckBox();
        readonly ProgressBar barra = new ProgressBar();
        readonly TextBox log = new TextBox();

        static readonly Color Fundo = Color.FromArgb(16, 25, 24), Texto = Color.FromArgb(236, 226, 205), Ouro = Color.FromArgb(214, 170, 92), Vermelho = Color.FromArgb(178, 52, 40);

        public Janela()
        {
            pacote = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "pacote");
            Text = "Dossiê Noir PT-BR · Instalador";
            ClientSize = new Size(640, 470); FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen; BackColor = Fundo; ForeColor = Texto; Font = new Font("Segoe UI", 9.5f);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            var titulo = new Label { Text = "DOSSIÊ NOIR", Font = new Font("Georgia", 22f, FontStyle.Bold), ForeColor = Ouro, AutoSize = true, Location = new Point(22, 16) };
            var sub = new Label { Text = "Legendas, fontes e dublagem PT-BR para L.A. Noire (Steam)", AutoSize = true, Location = new Point(25, 58) };
            lblJogo.SetBounds(25, 92, 470, 40); lblJogo.Text = "Procurando o jogo...";
            Botao(btnPasta, "Escolher pasta", 505, 92, 110); btnPasta.Click += delegate { EscolherPasta(); };
            lblAviso.SetBounds(25, 136, 590, 36); lblAviso.ForeColor = Ouro;
            chkAtalho.Text = "Criar atalho na área de trabalho (abre o jogo em francês, que mostra as transcrições das pistas em PT-BR)";
            chkAtalho.SetBounds(25, 174, 600, 36); chkAtalho.Checked = true;
            Botao(btnInstalar, "Instalar", 25, 216, 180); btnInstalar.BackColor = Vermelho; btnInstalar.Click += delegate { Rodar(Instalar); };
            Botao(btnDesinstalar, "Desinstalar (voltar ao original)", 215, 216, 240); btnDesinstalar.Click += delegate { Rodar(Desinstalar); };
            barra.SetBounds(25, 262, 590, 14);
            log.SetBounds(25, 286, 590, 164); log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical;
            log.BackColor = Color.FromArgb(10, 16, 15); log.ForeColor = Texto; log.BorderStyle = BorderStyle.FixedSingle; log.Font = new Font("Consolas", 9f);
            Controls.AddRange(new Control[] { titulo, sub, lblJogo, btnPasta, lblAviso, chkAtalho, btnInstalar, btnDesinstalar, barra, log });
            Shown += delegate { Iniciar(); };
        }

        void Botao(Button b, string t, int x, int y, int w)
        {
            b.Text = t; b.SetBounds(x, y, w, 34); b.FlatStyle = FlatStyle.Flat; b.FlatAppearance.BorderColor = Ouro;
            b.BackColor = Color.FromArgb(32, 44, 42); b.ForeColor = Texto; b.Cursor = Cursors.Hand;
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
                Log("Não encontrei a pasta 'pacote' ao lado do instalador.");
                Log("Extraia o arquivo baixado inteiro e rode o Instalar.exe de dentro da pasta.");
                btnInstalar.Enabled = false;
            }
            else
            {
                man = Manifesto.Ler(mpath);
                Log(man.Nome + " versão " + man.Versao + " · " + man.Arquivos.Count + " arquivos do jogo a atualizar");
                if (man.Uso == "pessoal") lblAviso.Text = "Pacote de uso pessoal (vozes de protótipo). Não compartilhe este pacote.";
            }
            new Thread(() =>
            {
                var p = Jogo.Procurar(Log);
                BeginInvoke(new Action(() => DefinirJogo(p)));
            }) { IsBackground = true }.Start();
        }

        void DefinirJogo(string p)
        {
            jogo = p;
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

        string PastaBackup() { return Path.Combine(jogo, "final", "pc", "_DossieNoir_backup"); }

        void Rodar(Action acao)
        {
            if (jogo == null) { MessageBox.Show(this, "Escolha a pasta do jogo primeiro.", Text); return; }
            if (Jogo.Aberto()) { MessageBox.Show(this, "Feche o L.A. Noire antes de continuar.", Text); return; }
            btnInstalar.Enabled = btnDesinstalar.Enabled = btnPasta.Enabled = false;
            new Thread(() =>
            {
                try { acao(); }
                catch (Exception ex) { Log("ERRO: " + ex.Message); BeginInvoke(new Action(() => MessageBox.Show(this, ex.Message, "Erro", MessageBoxButtons.OK, MessageBoxIcon.Error))); }
                finally
                {
                    BeginInvoke(new Action(() =>
                    {
                        btnInstalar.Enabled = man != null; btnPasta.Enabled = true;
                        btnDesinstalar.Enabled = File.Exists(Path.Combine(PastaBackup(), "instalado.json"));
                        Progresso(0);
                    }));
                }
            }) { IsBackground = true }.Start();
        }

        void Instalar()
        {
            var bk = PastaBackup();
            Directory.CreateDirectory(bk);
            // 1. Confere todos os arquivos antes de mexer em qualquer um.
            var origens = new Dictionary<Arquivo, string>();
            long precisa = 0;
            foreach (var a in man.Arquivos)
            {
                var alvo = Path.Combine(jogo, a.Alvo.Replace('/', '\\'));
                var guardado = Path.Combine(bk, Path.GetFileName(alvo));
                Log("Conferindo " + Path.GetFileName(alvo) + "...");
                if (File.Exists(guardado) && Pacotes.Assinatura(guardado) == a.OriginalAssinatura) origens[a] = guardado;
                else if (File.Exists(alvo) && Pacotes.Assinatura(alvo) == a.OriginalAssinatura) { origens[a] = null; }
                else throw new Exception(Path.GetFileName(alvo) + " não é o original da versão 2382 e não há backup dele.\n\n" +
                                         "Na Steam: botão direito no L.A. Noire > Propriedades > Arquivos instalados > Verificar integridade. Depois rode o instalador de novo.");
                precisa += a.NovoTamanho;
            }
            var livre = new DriveInfo(Path.GetPathRoot(jogo)).AvailableFreeSpace;
            if (livre < precisa + 512L * 1024 * 1024)
                throw new Exception(string.Format("Falta espaço no disco do jogo: precisa de {0:0.0} GB livres, há {1:0.0} GB.", precisa / 1e9, livre / 1e9));

            // 2. Guarda o original (move, sem copiar) e monta o novo a partir dele.
            int n = 0;
            foreach (var a in man.Arquivos)
            {
                n++;
                var alvo = Path.Combine(jogo, a.Alvo.Replace('/', '\\'));
                var nome = Path.GetFileName(alvo);
                var guardado = Path.Combine(bk, nome);
                if (origens[a] == null) { if (File.Exists(guardado)) File.Delete(guardado); File.Move(alvo, guardado); }
                Log(string.Format("[{0}/{1}] Instalando {2} ({3} trocas)...", n, man.Arquivos.Count, nome, a.Entradas.Count));
                var tmp = alvo + ".dossie_tmp";
                int idx = n;
                Action<double> prog = v => Progresso((idx - 1 + v) / man.Arquivos.Count);
                var sha = a.Tipo == "wad" ? Pacotes.RefazerWad(guardado, tmp, a, pacote, prog) : Pacotes.RefazerBig(guardado, tmp, a, pacote, prog);
                if (sha != a.NovoSha256) { File.Delete(tmp); throw new Exception(nome + ": o arquivo montado não confere. Nada foi trocado neste arquivo; o original está em " + bk); }
                if (File.Exists(alvo)) File.Delete(alvo);
                File.Move(tmp, alvo);
            }
            File.WriteAllText(Path.Combine(bk, "instalado.json"),
                new JavaScriptSerializer().Serialize(new { versao = man.Versao, data = DateTime.Now.ToString("s"), arquivos = man.Arquivos.Select(a => a.Alvo).ToArray() }), Encoding.UTF8);
            if (chkAtalho.Checked) CriarAtalho();
            Progresso(1);
            Log("Pronto! Originais guardados em " + bk);
            Log("Abra pelo atalho \"L.A. Noire PT-BR\" ou coloque --language french nas opções de inicialização da Steam.");
            BeginInvoke(new Action(() => MessageBox.Show(this, "Dossiê Noir PT-BR instalado.\n\nAbra o jogo pelo atalho \"L.A. Noire PT-BR\" na área de trabalho.", Text)));
        }

        void Desinstalar()
        {
            var bk = PastaBackup();
            var reg = Path.Combine(bk, "instalado.json");
            if (!File.Exists(reg)) { Log("Não há instalação do Dossiê Noir nesta pasta."); return; }
            foreach (var f in Directory.GetFiles(bk, "*.pc"))
            {
                var alvo = Path.Combine(jogo, "final", "pc", Path.GetFileName(f));
                Log("Restaurando " + Path.GetFileName(f) + "...");
                if (File.Exists(alvo)) File.Delete(alvo);
                File.Move(f, alvo);
            }
            File.Delete(reg);
            try { Directory.Delete(bk); } catch { }
            var atalho = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "L.A. Noire PT-BR.lnk");
            if (File.Exists(atalho)) File.Delete(atalho);
            Log("Jogo voltou ao original.");
            BeginInvoke(new Action(() => MessageBox.Show(this, "Pronto: o L.A. Noire voltou aos arquivos originais.", Text)));
        }

        void CriarAtalho()
        {
            var desk = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            var lingua = string.IsNullOrEmpty(man.IdiomaLauncher) ? "french" : man.IdiomaLauncher;
            string steam = null;
            try { using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam")) steam = k == null ? null : k.GetValue("SteamExe") as string; } catch { }
            if (string.IsNullOrEmpty(steam) || !File.Exists(steam)) { Log("Steam não encontrada: atalho não criado. Use --language " + lingua + " nas opções de inicialização."); return; }
            var shell = Type.GetTypeFromProgID("WScript.Shell");
            dynamic ws = Activator.CreateInstance(shell);
            dynamic lnk = ws.CreateShortcut(Path.Combine(desk, "L.A. Noire PT-BR.lnk"));
            lnk.TargetPath = steam.Replace('/', '\\');
            lnk.Arguments = "-applaunch " + man.SteamAppId + " --language " + lingua;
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
            int erros = 0;
            Directory.CreateDirectory(saida);
            foreach (var a in m.Arquivos)
            {
                var nome = Path.GetFileName(a.Alvo);
                var orig = Path.Combine(limpos, nome);
                if (!File.Exists(orig)) continue;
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

        [STAThread]
        static int Main(string[] args)
        {
            if (args.Length == 3 && args[0] == "--conferir") return Conferir(args[1], args[2]);
            Application.EnableVisualStyles();
            Application.Run(new Janela());
            return 0;
        }

    }
}
