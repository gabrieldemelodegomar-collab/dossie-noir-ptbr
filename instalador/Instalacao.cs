using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace DossieNoir
{
    static class Instalacao
    {
        internal static string PastaBackup(string jogo)
        {
            return Path.Combine(jogo, "final", "pc", "_DossieNoir_backup");
        }

        internal static bool TemOperacaoInterrompida(string jogo)
        {
            var bk = PastaBackup(jogo);
            return Directory.Exists(bk) && Directory.EnumerateDirectories(bk, ".*-*")
                .Any(p => File.Exists(Path.Combine(p, "trocas-em-curso")));
        }

        internal static string NomeAlvo(string alvo)
        {
            if (!Regex.IsMatch(alvo, @"\Afinal/pc/[a-zA-Z0-9_.]+\.pc\z") || alvo.Split('/')[2].StartsWith("."))
                throw new InvalidDataException("Caminho inválido no manifesto.");
            return alvo.Split('/')[2];
        }

        internal static void Verificar(Manifesto manifesto, string pacote)
        {
            if (manifesto.Arquivos.Count == 0 || manifesto.SteamAppId != 110800)
                throw new InvalidDataException("O manifesto está vazio ou pertence a outro jogo.");
            var alvos = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var arquivo in manifesto.Arquivos)
            {
                var nome = NomeAlvo(arquivo.Alvo);
                if (!alvos.Add(nome) || arquivo.Entradas.Count == 0 || arquivo.OriginalTamanho <= 0 || arquivo.NovoTamanho <= 0 ||
                    !(arquivo.Tipo == "big" || arquivo.Tipo == "wad") ||
                    !Regex.IsMatch(arquivo.OriginalAssinatura, @"\A[0-9a-f]{64}\z") ||
                    !Regex.IsMatch(arquivo.NovoSha256, @"\A[0-9a-f]{64}\z"))
                    throw new InvalidDataException("Manifesto inválido para " + nome + ".");
                var indices = new HashSet<int>();
                foreach (var entrada in arquivo.Entradas)
                {
                    if (entrada.I < 0 || !indices.Add(entrada.I) ||
                        !Regex.IsMatch(entrada.Dados, @"\A" + Regex.Escape(nome) + @"/[0-9a-f_]+\.bin\z"))
                        throw new InvalidDataException("Entrada inválida no pacote de " + nome + ".");
                    if (!File.Exists(Path.Combine(pacote, entrada.Dados)))
                        throw new FileNotFoundException("Pacote incompleto. Extraia o ZIP inteiro novamente: " + entrada.Dados);
                }
            }
        }

        private sealed class Troca
        {
            internal string Alvo;
            internal string Originais;
            internal string Preparado;
            internal string Anterior;
            internal Arquivo Arquivo;
        }

        private static void Limpar(string pasta)
        {
            try { if (Directory.Exists(pasta)) Directory.Delete(pasta, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        private static Exception Reverter(List<Troca> feitas, bool restauracao)
        {
            var falhas = new List<Exception>();
            for (int i = feitas.Count - 1; i >= 0; i--)
            {
                var troca = feitas[i];
                try { File.Replace(troca.Anterior, troca.Alvo, restauracao ? troca.Originais : null); }
                catch (Exception erro) { falhas.Add(erro); }
            }
            return falhas.Count == 0 ? null : new AggregateException(falhas);
        }

        internal static void Aplicar(string jogo, string pacote, Manifesto manifesto, Action<string> log, Action<double> progresso)
        {
            if (TemOperacaoInterrompida(jogo))
                throw new IOException("Há uma operação interrompida na pasta de backup. Preserve os arquivos de recuperação.");
            Verificar(manifesto, pacote);
            var bk = PastaBackup(jogo);
            var area = Path.Combine(bk, ".preparo-" + Guid.NewGuid().ToString("N"));
            var trocas = new List<Troca>();
            var feitas = new List<Troca>();
            var registro = Path.Combine(bk, "instalado.json");
            var preservar = false;

            foreach (var arquivo in manifesto.Arquivos)
            {
                var nome = NomeAlvo(arquivo.Alvo);
                var alvo = Path.Combine(jogo, "final", "pc", nome);
                var guardado = Path.Combine(bk, nome);
                var existeBackup = File.Exists(guardado);
                var original = existeBackup ? guardado : alvo;
                log("Verificando " + nome + "…");
                if (!File.Exists(alvo) || !File.Exists(original) ||
                    new FileInfo(original).Length != arquivo.OriginalTamanho ||
                    Pacotes.Assinatura(original) != arquivo.OriginalAssinatura)
                    throw new InvalidDataException(nome + " não corresponde aos dados limpos esperados deste pacote. Use uma cópia limpa do jogo ou recupere o backup antes de continuar.");
                trocas.Add(new Troca {
                    Arquivo = arquivo,
                    Alvo = alvo,
                    Originais = original,
                    Preparado = Path.Combine(area, nome + ".novo"),
                    Anterior = existeBackup ? Path.Combine(area, nome + ".anterior") : guardado
                });
            }
            if (File.Exists(registro))
            {
                var js = new JavaScriptSerializer();
                var reg = (Dictionary<string, object>)js.DeserializeObject(File.ReadAllText(registro, Encoding.UTF8));
                var alvos = new HashSet<string>(manifesto.Arquivos.Select(a => a.Alvo), StringComparer.OrdinalIgnoreCase);
                foreach (var item in (object[])reg["arquivos"])
                {
                    var anterior = (string)item;
                    NomeAlvo(anterior);
                    alvos.Add(anterior);
                }
                Guardar(jogo, pacote, manifesto, trocas, feitas, area, registro, alvos, log, progresso, ref preservar);
            }
            else
            {
                Guardar(jogo, pacote, manifesto, trocas, feitas, area, registro,
                        manifesto.Arquivos.Select(a => a.Alvo), log, progresso, ref preservar);
            }
        }

        private static void Guardar(string jogo, string pacote, Manifesto manifesto, List<Troca> trocas,
                                    List<Troca> feitas, string area, string registro, IEnumerable<string> alvos,
                                    Action<string> log, Action<double> progresso, ref bool preservar)
        {
            var necessario = manifesto.Arquivos.Sum(a => a.NovoTamanho) + 256L * 1024 * 1024;
            var disponivel = new DriveInfo(Path.GetPathRoot(jogo)).AvailableFreeSpace;
            if (disponivel < necessario)
                throw new IOException(string.Format("O disco do jogo precisa de {0:0.0} GB livres. Disponível: {1:0.0} GB.", necessario / 1e9, disponivel / 1e9));
            Directory.CreateDirectory(area);
            try
            {
                for (int indice = 0; indice < trocas.Count; indice++)
                {
                    var t = trocas[indice];
                    var i = indice;
                    log(string.Format("[{0}/{1}] Preparando {2}…", i + 1, trocas.Count, Path.GetFileName(t.Alvo)));
                    Action<double> pct = v => progresso((i + v) * .95 / trocas.Count);
                    var sha = t.Arquivo.Tipo == "wad"
                        ? Pacotes.RefazerWad(t.Originais, t.Preparado, t.Arquivo, pacote, pct)
                        : Pacotes.RefazerBig(t.Originais, t.Preparado, t.Arquivo, pacote, pct);
                    if (sha != t.Arquivo.NovoSha256 || new FileInfo(t.Preparado).Length != t.Arquivo.NovoTamanho)
                        throw new InvalidDataException("A conferência SHA-256 falhou em " + Path.GetFileName(t.Alvo) + ".");
                }
                var novoReg = Path.Combine(area, "novo.json");
                File.WriteAllText(novoReg, new JavaScriptSerializer().Serialize(new {
                    versao = manifesto.Versao, data = DateTime.Now.ToString("s"), arquivos = alvos.ToArray()
                }), Encoding.UTF8);
                if (Jogo.Aberto()) throw new IOException("Feche o L.A. Noire antes de aplicar os arquivos.");
                File.WriteAllText(Path.Combine(area, "trocas-em-curso"), manifesto.Versao);
                log("Todos os arquivos conferidos. Aplicando o mod…");
                foreach (var t in trocas)
                {
                    File.Replace(t.Preparado, t.Alvo, t.Anterior);
                    feitas.Add(t);
                }
                if (File.Exists(registro)) File.Replace(novoReg, registro, null);
                else File.Move(novoReg, registro);
            }
            catch (Exception erro)
            {
                var falha = Reverter(feitas, false);
                if (falha == null) throw;
                preservar = true;
                throw new IOException("Houve uma falha na restauração automática. Os arquivos de recuperação estão em " + area, new AggregateException(erro, falha));
            }
            finally
            {
                if (!preservar)
                {
                    File.Delete(Path.Combine(area, "trocas-em-curso"));
                    Limpar(area);
                }
            }
            progresso(1);
        }

        internal static void Restaurar(string jogo, Action<string> log)
        {
            if (TemOperacaoInterrompida(jogo))
                throw new IOException("Há uma operação interrompida na pasta de backup. Preserve os arquivos de recuperação.");
            var bk = PastaBackup(jogo);
            var reg = Path.Combine(bk, "instalado.json");
            if (!File.Exists(reg)) throw new FileNotFoundException("Nenhuma instalação feita por este instalador foi encontrada nesta pasta.");
            var js = new JavaScriptSerializer();
            var dados = (Dictionary<string, object>)js.DeserializeObject(File.ReadAllText(reg, Encoding.UTF8));
            var area = Path.Combine(bk, ".restauro-" + Guid.NewGuid().ToString("N"));
            var trocas = new List<Troca>();
            var feitas = new List<Troca>();
            var nomes = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var preservar = false;
            foreach (var item in (object[])dados["arquivos"])
            {
                var nome = NomeAlvo((string)item);
                var alvo = Path.Combine(jogo, "final", "pc", nome);
                var original = Path.Combine(bk, nome);
                if (!nomes.Add(nome) || !File.Exists(original) || !File.Exists(alvo))
                    throw new IOException("Faltam arquivos para restaurar " + nome + ". Nenhum arquivo foi trocado.");
                trocas.Add(new Troca { Alvo = alvo, Originais = original, Anterior = Path.Combine(area, nome) });
            }
            if (trocas.Count == 0) throw new InvalidDataException("O registro da instalação está vazio.");
            Directory.CreateDirectory(area);
            try
            {
                if (Jogo.Aberto()) throw new IOException("Feche o L.A. Noire antes de restaurar os arquivos.");
                File.WriteAllText(Path.Combine(area, "trocas-em-curso"), "restaurar");
                foreach (var t in trocas)
                {
                    log("Restaurando " + Path.GetFileName(t.Alvo) + "…");
                    File.Replace(t.Originais, t.Alvo, t.Anterior);
                    feitas.Add(t);
                }
                File.Delete(reg);
            }
            catch (Exception erro)
            {
                var falha = Reverter(feitas, true);
                if (falha == null) throw;
                preservar = true;
                throw new IOException("A restauração foi interrompida. Os arquivos de recuperação estão em " + area, new AggregateException(erro, falha));
            }
            finally
            {
                if (!preservar)
                {
                    File.Delete(Path.Combine(area, "trocas-em-curso"));
                    Limpar(area);
                }
            }
            if (!Directory.EnumerateFileSystemEntries(bk).Any()) Directory.Delete(bk);
        }
    }
}
