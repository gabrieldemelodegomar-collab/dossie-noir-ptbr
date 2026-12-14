using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace DossieNoir
{
    static class Atualizador
    {
        internal const string Executavel = "Jogar Dossie Noir.exe";
        internal const string MutexNome = "DossieNoirInstalador.Piloto";

        static void Atualizar(string jogo, Action<string> status)
        {
            var backup = Instalacao.PastaBackup(jogo);
            var js = new JavaScriptSerializer();
            var registro = (Dictionary<string, object>)js.DeserializeObject(File.ReadAllText(Path.Combine(backup, "instalado.json"), Encoding.UTF8));
            var atual = new Version((string)registro["versao"]);
            if (atual.Build < 0) atual = new Version(atual.Major, atual.Minor, 0);
            status("Procurando atualizações do Dossiê Noir…");
            var patch = PatchGitHub.Consultar(atual);
            if (patch == null || Jogo.Aberto()) return;
            var preparo = Path.Combine(backup, ".download-" + Guid.NewGuid().ToString("N"));
            if (new DriveInfo(Path.GetPathRoot(backup)).AvailableFreeSpace < patch.Tamanho)
                throw new IOException("Espaço insuficiente para baixar o patch.");
            Directory.CreateDirectory(preparo);
            try
            {
                var zip = Path.Combine(preparo, "patch.zip");
                var pasta = Path.Combine(preparo, "dados");
                patch.Baixar(zip, status);
                status("Conferindo e extraindo patch " + patch.Versao + "…");
                var manifesto = PatchGitHub.Extrair(zip, pasta, patch.Versao);
                File.Delete(zip);
                var alvos = new HashSet<string>(manifesto.Arquivos.Select(a => a.Alvo), StringComparer.OrdinalIgnoreCase);
                if (((object[])registro["arquivos"]).Cast<string>().Any(a => !alvos.Contains(a)))
                    throw new InvalidDataException("Este patch não contém todos os arquivos da versão instalada.");
                Instalacao.Aplicar(jogo, pasta, manifesto, status, v => { });
            }
            finally
            {
                try { Directory.Delete(preparo, true); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }

        static void AbrirSteam()
        {
            string steam = null;
            using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam"))
                if (k != null) steam = k.GetValue("SteamExe") as string;
            if (!string.IsNullOrEmpty(steam)) steam = steam.Replace('/', '\\');
            if (string.IsNullOrEmpty(steam) || !File.Exists(steam))
                throw new FileNotFoundException("Abra a Steam uma vez para registrar o caminho de instalação.");
            Process.Start(new ProcessStartInfo(steam, "-applaunch 110800 --language french") {
                WorkingDirectory = Path.GetDirectoryName(steam), UseShellExecute = false
            });
        }

        static bool ObterMutex(Mutex mutex)
        {
            try { return mutex.WaitOne(0); }
            catch (AbandonedMutexException) { return true; }
        }

        static void ConferirOperacao(string jogo)
        {
            if (Instalacao.TemOperacaoInterrompida(jogo))
                throw new IOException("Uma instalação foi interrompida. Confira o backup em " + Instalacao.PastaBackup(jogo) + " antes de jogar.");
        }

        static void Executar(string jogo, bool aplicar, bool offline, Action<string> status)
        {
            ConferirOperacao(jogo);
            if (Jogo.Aberto()) return;
            try
            {
                if (!offline) Atualizar(jogo, status);
            }
            catch (UnauthorizedAccessException)
            {
                if (aplicar) throw;
                status("Aguardando autorização do Windows para atualizar…");
                try
                {
                    using (var processo = Process.Start(new ProcessStartInfo(Application.ExecutablePath, "--aplicar")
                        { UseShellExecute = true, Verb = "runas" }))
                        processo.WaitForExit();
                }
                catch (Win32Exception e)
                {
                    if (e.NativeErrorCode != 1223) throw;
                }
            }
            catch (Exception e)
            {
                if (aplicar) throw;
                status("Atualização indisponível. Abrindo a versão instalada…");
                try { File.WriteAllText(Path.Combine(Path.GetTempPath(), "DossieNoir-atualizacao.log"), e.Message); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
            ConferirOperacao(jogo);
            if (!aplicar && !Jogo.Aberto()) AbrirSteam();
        }

        [STAThread]
        static int Main(string[] args)
        {
            bool aplicar = args.Length == 1 && args[0] == "--aplicar";
            bool offline = args.Length == 1 && args[0] == "--offline";
            var jogo = Path.GetDirectoryName(Application.ExecutablePath);
            if (!File.Exists(Path.Combine(jogo, Jogo.Exe)) ||
                !File.Exists(Path.Combine(Instalacao.PastaBackup(jogo), "instalado.json")))
            {
                MessageBox.Show("Execute Instalar.exe primeiro e abra o atalho L.A. Noire PT-BR.", "Dossiê Noir");
                return 1;
            }
            using (var unico = new Mutex(false, aplicar ? "DossieNoirAplicarPatch" : MutexNome))
            {
                if (!ObterMutex(unico)) return 1;
                try
                {
                    Application.EnableVisualStyles();
                    int codigo = 1;
                    using (var janela = new Form { Text = "Patch.br · Dossiê Noir", Width = 530, Height = 145,
                        StartPosition = FormStartPosition.CenterScreen, ControlBox = false, FormBorderStyle = FormBorderStyle.FixedDialog })
                    {
                        var mensagem = new Label { Dock = DockStyle.Fill, Padding = new Padding(14), Text = "Preparando o jogo…" };
                        janela.Controls.Add(mensagem);
                        janela.Shown += delegate
                        {
                            new Thread(() =>
                            {
                                try
                                {
                                    Executar(jogo, aplicar, offline, s => janela.BeginInvoke(new Action(() => mensagem.Text = s)));
                                    codigo = 0;
                                }
                                catch (Exception e)
                                {
                                    janela.Invoke(new Action(() => MessageBox.Show(janela, e.Message, janela.Text)));
                                }
                                finally { janela.BeginInvoke(new Action(janela.Close)); }
                            }) { IsBackground = true }.Start();
                        };
                        Application.Run(janela);
                    }
                    return codigo;
                }
                finally { unico.ReleaseMutex(); }
            }
        }
    }
}
