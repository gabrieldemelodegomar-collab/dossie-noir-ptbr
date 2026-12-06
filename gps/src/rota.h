// Calculo da rota (pontos x,z do mundo) do jogador ate o destino.
// Versao 1 (calibracao): linha reta. Sera trocada pelo A* sobre a malha de ruas (gps_ruas.bin).
#pragma once
static void rota_iniciar(const char* dir_jogo) { (void)dir_jogo; }
static int rota_pontos(float px, float pz, float dx, float dz, float* out, int max) {
    if (max < 2) return 0;
    out[0] = px; out[1] = pz; out[2] = dx; out[3] = dz;
    return 2;
}
