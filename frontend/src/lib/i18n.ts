export const messages = {
  en: {
    title: 'Message any wallet privately.',
    description:
      'Send end-to-end encrypted text messages directly between EVM wallet addresses. No email, no password, and no private encryption keys stored on the server.',
    wall: 'Explore the Million Canary Wall',
    inbox: 'Open full inbox',
    features: [
      'Your wallet is your identity',
      'Client-side end-to-end encryption',
      'Direct or deferred delivery'
    ],
    details: [
      'Sign a single-use login challenge with MetaMask. No seed phrase, gas fee or personal email required.',
      'Messages are encrypted locally in your browser with X25519 keys bound to your wallet signature.',
      'Reach active wallets immediately, or queue an encrypted message for wallets that have not activated encryption yet.'
    ],
    how: 'How private messaging works',
    faq: 'Frequently asked questions',
    questions: [
      [
        'Does signing in or sending a message cost gas?',
        'No. Signing in and binding your encryption key use off-chain wallet signatures with zero blockchain fees.'
      ],
      [
        'Can the server read my private messages?',
        'No. Plaintext is encrypted in your browser before upload and your private decryption key remains on your device (back it up from Security & backup).'
      ],
      [
        'Can I message a wallet that has not joined yet?',
        'Yes, enable deferred encrypted delivery when composing. Once the recipient activates encryption, open your inbox to release the queued copy.'
      ]
    ],
    wallHeading: 'Also on Canary: The Million Canary Wall',
    wallSummary:
      'Explore our collective 1,000 × 1,000 pixel AI art canvas, creator galleries and daily wall history.',
    history: 'Explore the wall history'
  },
  it: {
    title: 'Scrivi privatamente a qualsiasi wallet.',
    description:
      'Invia messaggi di testo cifrati end-to-end direttamente tra indirizzi wallet EVM. Nessuna email, nessuna password e nessuna chiave privata salvata sul server.',
    wall: 'Esplora la Million Canary Wall',
    inbox: 'Apri la inbox completa',
    features: [
      'Il tuo wallet è la tua identità',
      'Cifratura end-to-end nel browser',
      'Consegna diretta o differita'
    ],
    details: [
      'Accedi firmando una challenge monouso con MetaMask. Nessuna seed phrase, nessuna commissione gas e nessuna email.',
      'I messaggi vengono cifrati localmente sul tuo dispositivo con chiavi X25519 certificate dalla firma del tuo wallet.',
      'Invia subito ai wallet attivi oppure metti in coda un messaggio cifrato per chi non ha ancora attivato la cifratura.'
    ],
    how: 'Come funzionano i messaggi privati',
    faq: 'Domande frequenti',
    questions: [
      [
        'Accedere o inviare un messaggio costa gas?',
        'No. Il login e la registrazione della chiave pubblica usano firme off-chain gratuite su MetaMask.'
      ],
      [
        'Il server può leggere i miei messaggi?',
        'No. Il testo viene cifrato nel browser prima dell’invio e la chiave privata resta solo sul tuo dispositivo (esporta un backup cifrato da Security & backup).'
      ],
      [
        'Posso scrivere a un wallet non ancora registrato?',
        'Sì, spuntando la consegna differita cifrata. Quando il destinatario attiverà la cifratura potrai rilasciare il messaggio dalla tua inbox.'
      ]
    ],
    wallHeading: 'Scopri anche la Million Canary Wall',
    wallSummary:
      'Esplora la tela collettiva da 1.000 × 1.000 pixel con opere AI della community e cronologia storica.',
    history: 'Esplora la storia della wall'
  }
};
export type Lang = keyof typeof messages;
