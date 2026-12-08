# Zoom Fatos

Bastidores das animações 3D do canal Zoom Fatos: como cada vídeo foi construído no Blender.
São produções minhas, feitas com o auxílio do Claude ou do Antigravity, e não inteiramente por IA.

## Como a pipeline funciona

1. `timeline.py` define falas, cortes de câmera e eventos.
2. `scene.py` monta a cena, os materiais, as luzes e a câmera.
3. `contact.py` gera uma grade de quadros para revisão antes do render.
4. `render_chunks.py` renderiza em lotes e `verify_frames.py` confere os quadros.
5. `encode.py` gera o vídeo final.

Narração, trilha sonora, modelos 3D de terceiros e arquivos `.blend` não fazem parte deste repositório.
Os caminhos locais foram trocados por `CAMINHO_LOCAL`, então os scripts são para consulta e estudo.

## Vídeos

| Vídeo | Com auxílio de |
| :--- | :--- |
| [O freio de carbono da Fórmula 1](3D/01-freio-de-carbono-f1) | Claude |
| [A enguia elétrica](3D/02-enguia-eletrica) | Claude |
| [O pássaro e o trem-bala](3D/03-martim-pescador-e-trem-bala) | Claude |
| [Um freio para o átomo](3D/04-um-freio-para-o-atomo) | Claude |
| [O mistério do aço de Damasco](3D/05-aco-de-damasco) | Claude |
| [O cabo submarino da internet](3D/06-cabo-submarino) | Claude |
| [Alan Turing e o código Enigma](3D/07-alan-turing-enigma) | Claude |
| [Aço de Damasco Wootz](3D/08-aco-de-damasco-wootz) | Antigravity |
