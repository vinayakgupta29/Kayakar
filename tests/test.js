// Devanagari consonants (Hindi)
const consonants = [
    "क", "ख", "ग", "घ", "ङ",
    "च", "छ", "ज", "झ", "ञ",
    "त", "थ", "द", "ध", "न",
    "प", "फ", "ब", "भ", "म",
    "य", "र", "ल", "व",
    "श", "स", "ह",
    "क्श", "त्र", "ज्ञ"
];

// Vowel matras ("" represents inherent 'अ')
const matras = [
    { symbol: "", vowel: "अ" },
    { symbol: "ा", vowel: "आ" },
    { symbol: "ि", vowel: "इ" },
    { symbol: "ी", vowel: "ई" },
    { symbol: "ु", vowel: "उ" },
    { symbol: "ू", vowel: "ऊ" },
    { symbol: "ृ", vowel: "ऋ" },
    { symbol: "े", vowel: "ए" },
    { symbol: "ै", vowel: "ऐ" },
    { symbol: "ो", vowel: "ओ" },
    { symbol: "ौ", vowel: "औ" },
    { symbol: "ं", vowel: "अं" },  // Anusvara (bindu)
    { symbol: "ँ", vowel: "अँ" },  // Chandrabindu
    { symbol: "ः", vowel: "अः" },   // Visarga
    { symbol: "्", vowel: "अ्" }  // Halant / Virama
];

// Generate CV combinations
let combinations = [];

consonants.forEach(c => {
    matras.forEach(m => {
        combinations.push(c + m.symbol);
    });
    combinations.push("\n \\")
});

// Output
console.log(combinations.join(" "));