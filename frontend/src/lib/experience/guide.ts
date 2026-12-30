export type Language = 'en' | 'it';
export const guide = {
 en: {
  title:'Your first piece of the web.', intro:'Explore first. Connect when you are ready. No wallet is needed to browse.',
  next:'Next', back:'Back', step:'Step', explore:'Explore the wall', inbox:'Open inbox', help:'Help & safety',
  steps:[
   {title:'Look around.', body:'The Million Canary Wall is a shared 1,000 × 1,000 pixel canvas. Explore published art and choose an open rectangle in 10-pixel increments.', note:'Browsing and requesting a quote do not require a wallet.'},
   {title:'Connect your wallet.', body:'Use MetaMask with a wallet you control. Sign the login challenge to prove your address. The login signature is not a payment.', note:'Never enter a recovery phrase or private key into this site. Check the site origin and the message before signing.'},
   {title:'Know your price.', body:'Choose a size and position, then request a server quote. Higher positions can cost more. The reservation shows the exact amount, network, token and recipient.', note:'Pay only when the checkout is enabled and all details match. A network gas fee may be separate. If you have already sent funds, verify the existing transaction instead of paying again.'},
   {title:'Create & connect.', body:'After a verified purchase, open Studio to create images with your AI credits and submit a draft for review. Open Inbox to set up your local encryption key and send text.', note:'Standard deferred messages need the sender to return. Experimental offline delivery uses two release authorities and is not pure end-to-end encryption.'}
  ],
  faq:[
   ['Do I need cryptocurrency to look around?','No. Browsing the public wall and getting a quote are free. Only an enabled purchase requires USDC and enough native currency for network fees.'],
   ['Is a wallet signature a payment?','The platform login challenge is a message signature, not a transfer. Always read the request; other wallet signatures can authorize sensitive actions. Never sign a request you do not understand.'],
   ['I sent a payment but the wall did not update.','Open Wall → My orders → Open order, and use Verify existing payment with the transaction hash. Do not send a second payment. A late or unmatched payment may need manual review.'],
   ['Can I publish any image?','No. Artwork must comply with the content policy and pass review. A paid space is required for generating and publishing artwork.'],
   ['What if I lose my messaging device?','Export an encrypted key backup from Inbox → Security before losing access. A wallet signature alone does not recover the local encryption key.'],
   ['Can I message someone who has never signed in?','Standard deferred delivery requires the sender to return after the recipient activates encryption. An experimental two-authority option, where enabled, has additional trust assumptions.'],
   ['How can I report a public artwork?','Open the artwork page and use its reporting form with a connected wallet. A public support contact is not yet configured.']
  ]
 },
 it: {
  title:'Il tuo primo pezzo di web.', intro:'Esplora liberamente. Collega il wallet quando sei pronto. Per navigare non serve un wallet.',
  next:'Avanti', back:'Indietro', step:'Passo', explore:'Esplora la wall', inbox:'Apri la posta', help:'Aiuto e sicurezza',
  steps:[
   {title:'Dai un’occhiata.',body:'La Million Canary Wall è una tela condivisa da 1.000 × 1.000 pixel. Esplora le opere e scegli un rettangolo libero con incrementi di 10 pixel.',note:'Navigazione e preventivo non richiedono un wallet.'},
   {title:'Collega il wallet.',body:'Usa MetaMask con un wallet che controlli. Firma il messaggio di accesso per provare il tuo indirizzo. La firma di accesso non è un pagamento.',note:'Non inserire mai frase di recupero o chiave privata. Verifica dominio e messaggio prima di firmare.'},
   {title:'Verifica il prezzo.',body:'Scegli dimensioni e posizione e chiedi un preventivo al server. In alto il prezzo può essere maggiore. La prenotazione mostra importo esatto, rete, token e destinatario.',note:'Paga solo se il checkout è attivo e i dati coincidono. Le commissioni di rete possono essere separate. Se hai già pagato, verifica la transazione esistente senza pagare di nuovo.'},
   {title:'Crea e comunica.',body:'Dopo un acquisto verificato, usa Studio per generare immagini con i crediti AI e invia una bozza in moderazione. In Inbox configura la chiave locale e invia testo.',note:'La consegna differita standard richiede il ritorno del mittente. Quella offline sperimentale usa due autorità e non è E2EE pura.'}
  ],
  faq:[
   ['Servono criptovalute per esplorare?','No. La wall e il preventivo sono gratuiti. Per un acquisto abilitato servono USDC e la valuta nativa per le commissioni di rete.'],
   ['Una firma del wallet è un pagamento?','La firma di accesso è una firma di messaggio, non un trasferimento. Altre firme possono autorizzare azioni sensibili: leggi sempre la richiesta.'],
   ['Ho pagato ma la wall non si aggiorna.','Apri Wall → My orders → Open order e usa Verify existing payment con l’hash. Non pagare di nuovo. Un pagamento tardivo o non corrispondente può richiedere revisione manuale.'],
   ['Posso pubblicare qualsiasi immagine?','No. Le opere devono rispettare le regole dei contenuti e superare la moderazione. Per generare e pubblicare occorre uno spazio acquistato.'],
   ['Se perdo il dispositivo dei messaggi?','Esporta prima un backup cifrato da Inbox → Security. La firma del wallet da sola non recupera la chiave locale.'],
   ['Posso scrivere a chi non è registrato?','La consegna differita standard richiede il ritorno del mittente dopo l’attivazione della cifratura del destinatario. L’opzione sperimentale offline, se abilitata, richiede fiducia in due autorità.'],
   ['Come segnalo un’opera?','Apri la pagina dell’opera e usa il modulo di segnalazione con un wallet collegato. Un contatto di assistenza pubblico non è ancora configurato.']
  ]
 }
} as const;
export const language = (value:string|null):Language => value==='it'?'it':'en';
export const guideStep = (value:number) => Number.isInteger(value)?Math.min(3,Math.max(0,value)):0;
