// Os 5 pedidos do carrossel, os mesmos que geraram as fotos (em inglês, como o modelo entende melhor).
// @img1 é a sua selfie; @img2 é uma segunda foto sua (opcional). Trechos entre colchetes ficam em âmbar: é o que você troca.
const IDENT = 'The main person is the person in @img1 and @img2 (the same real person). IDENTITY IS THE TOP PRIORITY: keep the exact same face shape, eyes, nose, ears, hair, hairline, beard (if any), skin tone and natural smile. Same real body type and height. Natural relaxed expression, no exaggerated faces. Frame from the waist up. They wear [a plain black crew-neck t-shirt].';
const FIM = 'Real phone-camera look: natural skin texture, light noise, candid and fun. The costumed people are fan cosplayers in movie-accurate costumes, instantly recognizable by costume, hair, makeup and props. No text, no captions, no watermark. Vertical portrait.';

const PEDIDOS = [
  { id: '01', lugar: 'O elenco todo', titulo: 'A estreia de Doomsday', quem: 'Deadpool, Wolverine, Capitão América, Ciclope, Destino, Loki, Professor X, Fera, Mística, Coisa, Sam Wilson e Noturno',
    pedido: `A huge group photo at a movie premiere in a grand cinema lobby with a red carpet, premiere posters, photographers and warm lights. Photorealistic smartphone selfie, slight wide-angle.

${IDENT} They are NOT taking the selfie and their arms are NOT stretched toward the camera: they stand in the center with one arm around the shoulders of the clawed cosplayer, laughing.

The selfie is taken by the red and black masked mercenary cosplayer at the left edge in the foreground: full red mask with white eyes, his arm stretched toward the camera holding the phone, the other hand making a goofy peace sign, katana handles behind his shoulders.

Next to the main person, the clawed mutant cosplayer in a yellow and blue suit, wild dark hair swept into two points, thick sideburns, metal claws out, laughing.

Behind them, all smiling: the star-spangled captain with his navy helmet-mask with a white "A" and the round shield; the visor mutant with a ruby-red visor and a blue and yellow X suit; the armored villain with a silver metal mask and a green hooded cloak; the Norse trickster with the golden horned helmet and green leather coat; the bald telepathic professor, around 80, in a wheelchair, two fingers on his temple; the furry blue beast in spectacles; the shape-shifter with blue scaly skin and red hair; the blue-skinned teleporter with a pointed tail on the balcony above; the huge orange rocky man with a "4" belt, flexing; the winged hero with metal wings and red goggles.

${FIM}` },
  { id: '02', lugar: 'No trabalho', titulo: 'Invadiram o meu escritório', quem: 'Destino, Thor, Sam Wilson, Coisa, Loki, Wolverine e Deadpool',
    pedido: `Photorealistic smartphone selfie taken with the front camera in 0.5x ultra-wide mode, held at arm's length by the main person.

${IDENT}

Location: [a small cozy home office: a wooden desk with two monitors, a microphone on a boom arm, a ring light, a keyboard, a mug, a small plant, warm late-afternoon light through the window].

Crammed around them: a man in a full dark metal faceplate mask and green hooded cloak leaning over the desk; a huge blond bearded warrior with dark armor, red cape and a short heavy hammer, laughing; a man in a red-white-and-blue winged suit holding a round star shield; a giant made of orange rocks squeezed against the ceiling; a man with slicked-back black hair and a golden horned helmet smirking; a stocky man in a yellow-and-blue suit with metal claws out; a man in a full red mask making bunny ears behind the main person's head. Everyone looks at the phone and makes a goofy face; the main person smiles.

Everyone crammed tightly into the frame, faces large and sharp, slight ultra-wide distortion near the edges. ${FIM}` },
  { id: '03', lugar: 'Fazendo a feira', titulo: 'Na feira com o vilão', quem: 'Destino, Thor, Loki e Coisa',
    pedido: `Ultra-realistic smartphone group selfie at a busy Brazilian open-air street market (feira livre) on a sunny morning: striped canvas awnings, wooden stalls full of lettuce, tomatoes, carrots, bananas and watermelons, shoppers blurred behind.

${IDENT} They hold a mesh shopping bag full of vegetables, with an amused smile, looking at the lens. They are NOT holding the phone.

The selfie is taken by a cosplayer in a villain costume: his armored metal hand holding the phone is visible at the edge of the frame; he wears a full dark riveted metal faceplate mask, green hooded cloak and dark armor with a gold chain, and holds up a tomato, inspecting it very seriously.

Next to them, a cosplay warrior with long blond hair and beard, dark armor and red cape, smelling a bunch of fresh herbs with a big smile; and a cosplay trickster with shoulder-length black hair, the golden helmet with long curved horns and green-and-black leather armor, tasting a grape with a sly smile. Behind them, a cosplayer in a huge orange rocky costume carries two watermelons under his arms, laughing.

Everyone packed tightly and posing for the selfie. ${FIM}` },
  { id: '04', lugar: 'O mais engraçado', titulo: 'O ônibus lotado', quem: 'Coisa, Noturno, Homem-Aranha e Professor X',
    pedido: `A funny photorealistic smartphone selfie inside a packed city bus in the daytime, yellow handrails, regular commuters squeezed all around, sunlight through the windows.

${IDENT} They are NOT taking the selfie: they are squeezed in the middle holding the overhead yellow bar with one hand, laughing naturally, looking at the camera.

Around them:
- The selfie is taken by a cosplayer in a big orange rocky costume with a "4" belt, sitting on the right, his huge rocky arm holding the phone, grinning.
- Hanging upside down from the ceiling bar at the top left, a cosplayer with blue skin, yellow eyes, curly dark hair, a pointed blue tail and a red and black costume, grinning.
- Upper right, a cosplayer in a red and blue spider suit with the full mask on, clinging sideways to the bus wall near the ceiling, one hand doing the web-shooter gesture.
- In front, in a wheelchair, an elderly bald man around 80, deeply wrinkled, dark three-piece suit and tie, two fingers on his temple, calm knowing smile.

${FIM}` },
  { id: '05', lugar: 'No carro', titulo: 'Carona para os dois', quem: 'Deadpool e Wolverine',
    pedido: `Photorealistic smartphone group selfie inside a compact car parked on a sunny street, daylight through the windows. Front camera mounted near the windshield: the main person is in the driver seat, one character in the passenger seat and the other leaning forward from the back seat between the front seats.

${IDENT} They look straight into the lens with a relaxed smile.

Around them, both posing for the selfie: a man in a full red-and-black mask and suit with two swords on his back, very close to the lens, making bunny ears behind the main person and holding a bag of snacks; a stocky man in a yellow-and-blue suit with three metal claws out from each fist, annoyed face, mask pushed back.

Everyone packed tightly so the frame is full. ${FIM}` },
];

const icone = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>';
const escH = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
document.getElementById('lista').innerHTML = PEDIDOS.map((p, i) => `
  <article class="foto">
    <figure><img src="fotos/${p.id}.jpg" alt="Selfie gerada por IA: ${escH(p.titulo)}." loading="${i < 2 ? 'eager' : 'lazy'}" width="600" height="900"><figcaption>${p.id} / 05 · Feita com IA</figcaption></figure>
    <div class="corpo">
      <h3><small>${escH(p.lugar)}</small>${escH(p.titulo)}</h3>
      <p class="quem">${escH(p.quem)}</p>
      <div class="pedido"><header><button class="bt" type="button" data-abre aria-expanded="false" aria-controls="pr-${p.id}">Ver prompt</button><button class="copiar" type="button">${icone} Copiar prompt</button></header><pre id="pr-${p.id}" hidden>${escH(p.pedido)}</pre></div>
    </div>
  </article>`).join('');
