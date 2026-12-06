// GPS Dossie Noir - desenha a rota no minimapa do L.A. Noire (build 2382), dentro do jogo (Direct3D 9).
// Carregada pelo jogo como dinput8.dll (proxy). Fluxo:
//  1) DllMain troca, na tabela de importacao do LANoire.exe, d3d9!Direct3DCreate9 pela nossa versao;
//  2) nossa versao engata IDirect3D9::CreateDevice; no device criado engatamos EndScene;
//  3) sondas nas vtables de UIMiniMap e NavigationManager capturam os objetos vivos (`this`);
//  4) em cada EndScene, se o minimapa foi desenhado neste quadro, desenhamos a rota por cima dele,
//     recortada no circulo, girando e com zoom igual ao minimapa.
// Teclas de calibracao (gravadas em gps.ini): F5/F6 escala, F7/F8 giro, F9 espelha, F10 liga/desliga, F11 raio.
#include <windows.h>
#include <d3d9.h>
#include <stdio.h>
#include <math.h>
#include "rota.h"

// ---------------- proxy dinput8 ----------------
typedef HRESULT(WINAPI* DI8Create_t)(HINSTANCE, DWORD, REFIID, LPVOID*, LPUNKNOWN);
static DI8Create_t g_real = nullptr;
extern "C" __declspec(dllexport) HRESULT WINAPI DirectInput8Create(HINSTANCE a, DWORD b, REFIID c, LPVOID* d, LPUNKNOWN e) {
    if (!g_real) {
        char p[MAX_PATH]; GetSystemDirectoryA(p, MAX_PATH); strcat_s(p, "\\dinput8.dll");
        HMODULE h = LoadLibraryA(p); if (h) g_real = (DI8Create_t)GetProcAddress(h, "DirectInput8Create");
    }
    return g_real ? g_real(a, b, c, d, e) : E_FAIL;
}

static char g_dir[MAX_PATH];
static void logf(const char* fmt, ...) {
    char p[MAX_PATH]; sprintf_s(p, "%s\\gps.log", g_dir);
    FILE* f; if (fopen_s(&f, p, "a") || !f) return;
    va_list ap; va_start(ap, fmt); vfprintf(f, fmt, ap); va_end(ap); fclose(f);
}

// ---------------- sondas (capturam `this`) ----------------
// mesma tecnica da sonda: thunk que conta a chamada, guarda ecx e segue para a funcao original.
enum { A_MINI, A_NAV, NA };
static const DWORD VT[NA] = { 0x11f9844, 0x11fefa4 };
static const int   VN[NA] = { 21, 7 };
static volatile LONG g_cont[NA][32];
static volatile DWORD g_this[NA][32];
static DWORD g_orig[NA][32];

static void sondar() {
    BYTE* mem = (BYTE*)VirtualAlloc(nullptr, NA * 32 * 32, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    for (int a = 0; a < NA; a++) {
        DWORD* vt = (DWORD*)VT[a]; DWORD old;
        VirtualProtect(vt, VN[a] * 4, PAGE_READWRITE, &old);
        for (int i = 0; i < VN[a]; i++) {
            g_orig[a][i] = vt[i]; BYTE* t = mem + (a * 32 + i) * 32;
            t[0] = 0xF0; t[1] = 0xFF; t[2] = 0x05; *(DWORD*)(t + 3) = (DWORD)&g_cont[a][i];
            t[7] = 0x89; t[8] = 0x0D; *(DWORD*)(t + 9) = (DWORD)&g_this[a][i];
            t[13] = 0xFF; t[14] = 0x25; *(DWORD*)(t + 15) = (DWORD)&g_orig[a][i];
            vt[i] = (DWORD)t;
        }
        VirtualProtect(vt, VN[a] * 4, old, &old);
    }
}

// ---------------- configuracao ----------------
struct Cfg { float escala, giro, raio; int espelho, ligado; } g_cfg = { 1.0f, 0.0f, 215.0f, 0, 1 };
static void cfg_salvar() {
    char p[MAX_PATH]; sprintf_s(p, "%s\\gps.ini", g_dir); FILE* f;
    if (!fopen_s(&f, p, "w") && f) { fprintf(f, "%f %f %f %d %d\n", g_cfg.escala, g_cfg.giro, g_cfg.raio, g_cfg.espelho, g_cfg.ligado); fclose(f); }
    logf("cfg escala=%.3f giro=%.1f raio=%.0f espelho=%d ligado=%d\n", g_cfg.escala, g_cfg.giro, g_cfg.raio, g_cfg.espelho, g_cfg.ligado);
}
static void cfg_ler() {
    char p[MAX_PATH]; sprintf_s(p, "%s\\gps.ini", g_dir); FILE* f;
    if (!fopen_s(&f, p, "r") && f) { fscanf_s(f, "%f %f %f %d %d", &g_cfg.escala, &g_cfg.giro, &g_cfg.raio, &g_cfg.espelho, &g_cfg.ligado); fclose(f); }
}
static bool tecla(int vk) { static SHORT ant[256]; SHORT s = GetAsyncKeyState(vk); bool d = (s & 0x8000) && !(ant[vk] & 0x8000); ant[vk] = s; return d; }

// ---------------- leitura segura da memoria do jogo ----------------
template <class T> static bool ler(DWORD end, T& v) { __try { v = *(T*)end; return true; } __except (1) { return false; } }

// ---------------- desenho ----------------
struct V { float x, y, z, rhw; DWORD c; };
static void quad_linha(V* out, int& n, float x0, float y0, float x1, float y1, float w, DWORD c) {
    float dx = x1 - x0, dy = y1 - y0, L = sqrtf(dx * dx + dy * dy); if (L < 0.5f) return;
    float nx = -dy / L * w * 0.5f, ny = dx / L * w * 0.5f;
    V a = { x0 + nx, y0 + ny, 0, 1, c }, b = { x0 - nx, y0 - ny, 0, 1, c }, cc = { x1 + nx, y1 + ny, 0, 1, c }, d = { x1 - nx, y1 - ny, 0, 1, c };
    out[n++] = a; out[n++] = b; out[n++] = cc; out[n++] = b; out[n++] = d; out[n++] = cc;
}
// recorta o segmento p0->p1 (offsets relativos ao centro) no circulo de raio r
static bool recorta(float& x0, float& y0, float& x1, float& y1, float r) {
    float dx = x1 - x0, dy = y1 - y0, A = dx * dx + dy * dy; if (A < 1e-6f) return false;
    float B = 2 * (x0 * dx + y0 * dy), C = x0 * x0 + y0 * y0 - r * r, D = B * B - 4 * A * C;
    if (D < 0) return false;
    float s = sqrtf(D), t0 = (-B - s) / (2 * A), t1 = (-B + s) / (2 * A);
    if (t1 < 0 || t0 > 1) return false;
    if (t0 < 0) t0 = 0; if (t1 > 1) t1 = 1;
    float ax = x0 + dx * t0, ay = y0 + dy * t0; x1 = x0 + dx * t1; y1 = y0 + dy * t1; x0 = ax; y0 = ay; return true;
}

static LONG g_ult_mini = 0;
static UINT g_bbw = 0, g_bbh = 0;
static void desenhar(IDirect3DDevice9* dev) {
    if (tecla(VK_F10)) { g_cfg.ligado ^= 1; cfg_salvar(); }
    if (tecla(VK_F5)) { g_cfg.escala *= 1.1f; cfg_salvar(); }
    if (tecla(VK_F6)) { g_cfg.escala /= 1.1f; cfg_salvar(); }
    if (tecla(VK_F7)) { g_cfg.giro += 5; cfg_salvar(); }
    if (tecla(VK_F8)) { g_cfg.giro -= 5; cfg_salvar(); }
    if (tecla(VK_F9)) { g_cfg.espelho ^= 1; cfg_salvar(); }
    if (tecla(VK_F11)) { g_cfg.raio = g_cfg.raio > 300 ? 150 : g_cfg.raio + 10; cfg_salvar(); }
    // minimapa visivel = foi atualizado ha poucos EndScene; e so desenha no backbuffer (nao em texturas intermediarias)
    static int sem_mini = 99;
    LONG c = g_cont[A_MINI][10]; if (c != g_ult_mini) { sem_mini = 0; g_ult_mini = c; } else if (sem_mini < 99) sem_mini++;
    if (!g_cfg.ligado || sem_mini > 6) return;
    IDirect3DSurface9* rt = nullptr; D3DSURFACE_DESC sd = {};
    if (FAILED(dev->GetRenderTarget(0, &rt)) || !rt) return;
    rt->GetDesc(&sd); rt->Release();
    if (sd.Width != g_bbw || sd.Height != g_bbh) return;
    DWORD mini = g_this[A_MINI][10], nav = g_this[A_NAV][2] ? g_this[A_NAV][2] : g_this[A_NAV][4];
    if (!mini || !nav) return;
    float px, pz, dx, dz, cx, cy, rot, zoom, pu, pv;
    if (!ler(nav + 0x1170, px) || !ler(nav + 0x1178, pz) || !ler(nav + 0x10C0, dx) || !ler(nav + 0x10C8, dz)) return;
    if (dx == 0 && dz == 0) return;   // sem destino marcado
    if (!ler(mini + 0x70, cx) || !ler(mini + 0x74, cy) || !ler(mini + 0x128, rot) || !ler(mini + 0x11C, zoom)) return;
    if (!ler(mini + 0xD4, pu) || !ler(mini + 0xD8, pv)) return;
    if (cx < 1 || cy < 1 || zoom <= 0) return;

    // rota (pontos do mundo): por enquanto vem de rota.h (linha reta ate o destino ou caminho calculado)
    static float pts[2 * 4096]; int np = rota_pontos(px, pz, dx, dz, pts, 4096);
    if (np < 2) return;

    float th = rot + g_cfg.giro * 3.14159265f / 180.0f, cs = cosf(th), sn = sinf(th), k = g_cfg.escala * zoom;
    static V vb[6 * 4096]; int nv = 0;
    float ox = 0, oy = 0; bool tem = false;
    for (int i = 0; i < np; i++) {
        // mundo -> pixels do mapa (ajuste medido), relativo ao jogador
        float u = 0.5927f * pts[2 * i + 1] + 3957.3f - pu, v = -0.6005f * pts[2 * i] + 3173.9f - pv;
        if (g_cfg.espelho) u = -u;
        float sx = (u * cs - v * sn) * k, sy = (u * sn + v * cs) * k;
        if (tem) {
            float x0 = ox, y0 = oy, x1 = sx, y1 = sy;
            if (recorta(x0, y0, x1, y1, g_cfg.raio) && nv < 6 * 4095) {
                quad_linha(vb, nv, cx + x0, cy + y0, cx + x1, cy + y1, 9.0f, 0x30000000);   // sombra
                quad_linha(vb, nv, cx + x0, cy + y0, cx + x1, cy + y1, 6.0f, 0xE0F0B000);   // linha ambar
            }
        }
        ox = sx; oy = sy; tem = true;
    }
    if (!nv) return;

    IDirect3DStateBlock9* sb = nullptr;
    if (FAILED(dev->CreateStateBlock(D3DSBT_ALL, &sb))) return;
    dev->SetVertexShader(nullptr); dev->SetPixelShader(nullptr); dev->SetTexture(0, nullptr);
    dev->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE);
    dev->SetRenderState(D3DRS_ZENABLE, FALSE); dev->SetRenderState(D3DRS_ZWRITEENABLE, FALSE);
    dev->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
    dev->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA); dev->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE); dev->SetRenderState(D3DRS_LIGHTING, FALSE);
    dev->SetRenderState(D3DRS_STENCILENABLE, FALSE); dev->SetRenderState(D3DRS_SCISSORTESTENABLE, FALSE);
    dev->SetRenderState(D3DRS_ALPHATESTENABLE, FALSE); dev->SetRenderState(D3DRS_FILLMODE, D3DFILL_SOLID);
    dev->SetRenderState(D3DRS_COLORWRITEENABLE, 0xF); dev->SetRenderState(D3DRS_SRGBWRITEENABLE, FALSE);
    dev->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1); dev->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE);
    dev->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG1); dev->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_DIFFUSE);
    dev->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    dev->DrawPrimitiveUP(D3DPT_TRIANGLELIST, nv / 3, vb, sizeof(V));
    sb->Apply(); sb->Release();
}

// ---------------- ganchos Direct3D 9 ----------------
typedef HRESULT(WINAPI* EndScene_t)(IDirect3DDevice9*);
typedef HRESULT(WINAPI* CreateDevice_t)(IDirect3D9*, UINT, D3DDEVTYPE, HWND, DWORD, D3DPRESENT_PARAMETERS*, IDirect3DDevice9**);
typedef IDirect3D9* (WINAPI* Create9_t)(UINT);
static EndScene_t g_EndScene = nullptr; static CreateDevice_t g_CreateDevice = nullptr; static Create9_t g_Create9 = nullptr;

static HRESULT WINAPI meu_EndScene(IDirect3DDevice9* dev) {
    static bool falhou = false;
    if (!falhou) { __try { desenhar(dev); } __except (1) { falhou = true; logf("ERRO no desenho - GPS desligado nesta sessao\n"); } }
    return g_EndScene(dev);
}
static void troca_vt(void* obj, int slot, void* novo, void** orig) {
    DWORD* vt = *(DWORD**)obj; DWORD old;
    if ((void*)vt[slot] == novo) return;
    VirtualProtect(&vt[slot], 4, PAGE_READWRITE, &old); *orig = (void*)vt[slot]; vt[slot] = (DWORD)novo; VirtualProtect(&vt[slot], 4, old, &old);
}
static HRESULT WINAPI meu_CreateDevice(IDirect3D9* d3d, UINT a, D3DDEVTYPE t, HWND w, DWORD f, D3DPRESENT_PARAMETERS* pp, IDirect3DDevice9** out) {
    HRESULT hr = g_CreateDevice(d3d, a, t, w, f, pp, out);
    if (SUCCEEDED(hr) && out && *out && !g_EndScene) {
        if (pp) { g_bbw = pp->BackBufferWidth; g_bbh = pp->BackBufferHeight; }
        if (!g_bbw || !g_bbh) { RECT r; GetClientRect(pp && pp->hDeviceWindow ? pp->hDeviceWindow : w, &r); g_bbw = r.right; g_bbh = r.bottom; }
        troca_vt(*out, 42, (void*)meu_EndScene, (void**)&g_EndScene);
        logf("device criado %ux%u - EndScene engatado\n", pp ? pp->BackBufferWidth : 0, pp ? pp->BackBufferHeight : 0);
    }
    return hr;
}
static IDirect3D9* WINAPI meu_Create9(UINT sdk) {
    IDirect3D9* d = g_Create9(sdk);
    if (d && !g_CreateDevice) troca_vt(d, 16, (void*)meu_CreateDevice, (void**)&g_CreateDevice);
    return d;
}
// troca d3d9!Direct3DCreate9 na tabela de importacao do executavel
static void engatar_iat() {
    BYTE* base = (BYTE*)GetModuleHandleA(nullptr);
    IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)(base + ((IMAGE_DOS_HEADER*)base)->e_lfanew);
    auto& dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    for (IMAGE_IMPORT_DESCRIPTOR* imp = (IMAGE_IMPORT_DESCRIPTOR*)(base + dir.VirtualAddress); imp->Name; imp++) {
        if (_stricmp((char*)(base + imp->Name), "d3d9.dll")) continue;
        IMAGE_THUNK_DATA* nomes = (IMAGE_THUNK_DATA*)(base + imp->OriginalFirstThunk);
        IMAGE_THUNK_DATA* iat = (IMAGE_THUNK_DATA*)(base + imp->FirstThunk);
        for (; nomes->u1.AddressOfData; nomes++, iat++) {
            if (nomes->u1.Ordinal & IMAGE_ORDINAL_FLAG) continue;
            char* nm = (char*)((IMAGE_IMPORT_BY_NAME*)(base + nomes->u1.AddressOfData))->Name;
            if (!strcmp(nm, "Direct3DCreate9")) {
                DWORD old; VirtualProtect(&iat->u1.Function, 4, PAGE_READWRITE, &old);
                g_Create9 = (Create9_t)iat->u1.Function; iat->u1.Function = (DWORD)meu_Create9;
                VirtualProtect(&iat->u1.Function, 4, old, &old);
                logf("Direct3DCreate9 engatado\n");
            }
        }
    }
}

BOOL APIENTRY DllMain(HMODULE h, DWORD motivo, LPVOID) {
    if (motivo == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
        GetModuleFileNameA(nullptr, g_dir, MAX_PATH);
        char* s = strrchr(g_dir, '\\'); if (s) *s = 0;
        // so mexe se for o executavel conhecido (build 2382): confere a vtable do UIMiniMap
        DWORD v = 0;
        if (!ler(VT[A_MINI], v) || v < 0x401000 || v > 0x1086000) { logf("executavel desconhecido - GPS inativo\n"); return TRUE; }
        logf("=== GPS Dossie Noir carregado ===\n");
        cfg_ler(); rota_iniciar(g_dir);
        sondar(); engatar_iat();
    }
    return TRUE;
}
