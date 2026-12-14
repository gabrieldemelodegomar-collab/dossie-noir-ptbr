using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace DossieNoir
{
    sealed class PatchGitHub
    {
        internal const string Nome = "Dossie-Noir-Patch-v1.zip";
        const string Repo = "gabrieldemelodegomar-collab/dossie-noir-ptbr";
        const int MaxJson = 12 * 1024 * 1024;
        internal Version Versao;
        internal string Url, Sha256;
        internal long Tamanho;

        internal static PatchGitHub Selecionar(string json, Version instalada)
        {
            var js = new JavaScriptSerializer { MaxJsonLength = MaxJson };
            var release = (Dictionary<string, object>)js.DeserializeObject(json);
            if ((bool)release["draft"] || (bool)release["prerelease"]) return null;
            var tag = (string)release["tag_name"];
            Version versao;
            if (!Regex.IsMatch(tag, @"\Av[0-9]+\.[0-9]+\.[0-9]+\z") ||
                !Version.TryParse(tag.Substring(1), out versao) || versao <= instalada) return null;
            foreach (Dictionary<string, object> asset in (object[])release["assets"])
            {
                if ((string)asset["name"] != Nome || (string)asset["state"] != "uploaded") continue;
                var url = "https://github.com/" + Repo + "/releases/download/" + tag + "/" + Nome;
                var tamanho = Convert.ToInt64(asset["size"]);
                object digest;
                if (!asset.TryGetValue("digest", out digest) || !(digest is string) ||
                    !Regex.IsMatch((string)digest, @"\Asha256:[0-9a-f]{64}\z") ||
                    (string)asset["browser_download_url"] != url || tamanho <= 0 || tamanho >= 2L * 1024 * 1024 * 1024)
                    throw new InvalidDataException("O patch desta versão ainda não pôde ser validado.");
                return new PatchGitHub { Versao = versao, Url = url, Sha256 = ((string)digest).Substring(7), Tamanho = tamanho };
            }
            return null;
        }

        static HttpWebResponse Abrir(string url)
        {
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
            var destino = new Uri(url);
            for (var i = 0; i < 4; i++)
            {
                if (destino.Scheme != Uri.UriSchemeHttps || !destino.IsDefaultPort ||
                    !new[] { "api.github.com", "github.com", "release-assets.githubusercontent.com",
                             "objects.githubusercontent.com" }.Contains(destino.Host))
                    throw new InvalidDataException("O GitHub enviou um destino de download inesperado.");
                var req = (HttpWebRequest)WebRequest.Create(destino);
                req.AllowAutoRedirect = false;
                req.UserAgent = "DossieNoir-Patchbr/1";
                req.Accept = destino.Host == "api.github.com" ? "application/vnd.github+json" : "application/octet-stream";
                req.Timeout = 5000;
                req.ReadWriteTimeout = 12000;
                var resposta = (HttpWebResponse)req.GetResponse();
                if (resposta.StatusCode == HttpStatusCode.OK) return resposta;
                using (resposta)
                {
                    var location = resposta.Headers["Location"];
                    if ((int)resposta.StatusCode < 300 || (int)resposta.StatusCode > 399 || string.IsNullOrEmpty(location))
                        throw new IOException("Resposta inesperada ao consultar o GitHub.");
                    destino = new Uri(destino, location);
                }
            }
            throw new IOException("O GitHub redirecionou o download muitas vezes.");
        }

        static long Copiar(Stream origem, Stream saida, long limite, Action<long> acompanhar)
        {
            var buffer = new byte[256 * 1024];
            long total = 0;
            int lido;
            while ((lido = origem.Read(buffer, 0, buffer.Length)) != 0)
            {
                total += lido;
                if (total > limite) throw new InvalidDataException("O pacote excede o tamanho previsto.");
                saida.Write(buffer, 0, lido);
                acompanhar(total);
            }
            return total;
        }

        internal static PatchGitHub Consultar(Version instalada)
        {
            using (var resposta = Abrir("https://api.github.com/repos/" + Repo + "/releases/latest"))
            using (var memoria = new MemoryStream())
            {
                Copiar(resposta.GetResponseStream(), memoria, MaxJson, n => { });
                return Selecionar(Encoding.UTF8.GetString(memoria.ToArray()), instalada);
            }
        }

        internal void Baixar(string destino, Action<string> status)
        {
            using (var resposta = Abrir(Url))
            using (var origem = resposta.GetResponseStream())
            using (var arquivo = new FileStream(destino, FileMode.CreateNew))
            {
                long ultimo = -1;
                if (Tamanho != Copiar(origem, arquivo, Tamanho, n =>
                    {
                        long pct = (n * 100) / Tamanho;
                        if (pct != ultimo) { status("Baixando patch " + Versao + " · " + pct + "%"); ultimo = pct; }
                    }))
                    throw new InvalidDataException("O download veio incompleto.");
            }
            using (var sha = System.Security.Cryptography.SHA256.Create())
            using (var stream = File.OpenRead(destino))
                if (BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant() != Sha256)
                    throw new InvalidDataException("O SHA-256 do download não confere com o GitHub.");
        }

        internal static Manifesto Extrair(string zip, string pasta, Version versao)
        {
            using (var dados = ZipFile.OpenRead(zip))
            {
                long total = 0;
                var nomes = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var item in dados.Entries)
                {
                    var nome = item.FullName;
                    if (!(nome == "manifesto.json" ||
                          Regex.IsMatch(nome, @"\A[a-zA-Z0-9_][a-zA-Z0-9_.]*\.pc/[0-9a-f_]+\.bin\z")) ||
                        !nomes.Add(nome) || (nome == "manifesto.json" && item.Length > MaxJson))
                        throw new InvalidDataException("O ZIP de atualização contém um caminho inválido ou repetido.");
                    total = checked(total + item.Length);
                    if (total > 8L * 1024 * 1024 * 1024) throw new InvalidDataException("O patch descompactado é maior que o limite.");
                }
                if (!nomes.Contains("manifesto.json")) throw new InvalidDataException("O patch não contém manifesto.");
                if (new DriveInfo(Path.GetPathRoot(pasta)).AvailableFreeSpace < total)
                    throw new IOException("Espaço insuficiente para extrair o patch.");
                foreach (var item in dados.Entries)
                {
                    var alvo = Path.Combine(pasta, item.FullName);
                    Directory.CreateDirectory(Path.GetDirectoryName(alvo));
                    using (var entrada = item.Open())
                    using (var saida = new FileStream(alvo, FileMode.CreateNew))
                        if (Copiar(entrada, saida, item.Length, n => { }) != item.Length)
                            throw new InvalidDataException("O ZIP está incompleto.");
                }
            }
            var manifesto = Manifesto.Ler(Path.Combine(pasta, "manifesto.json"));
            if (manifesto.Uso != "publico" || manifesto.Versao != versao.ToString() || manifesto.IdiomaLauncher != "french")
                throw new InvalidDataException("O manifesto não corresponde à versão pública do patch.");
            Instalacao.Verificar(manifesto, pasta);
            return manifesto;
        }
    }
}
