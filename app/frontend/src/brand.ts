// Marketing imagery for the landing and auth pages. These are fixed, so the pages look
// the same whichever recipe catalogue the API serves (data-v1 has no photos).
// Photos: TheMealDB (free to use) and Wikimedia Commons (CC BY-SA).
export interface Showcase {
  name: string
  minutes: number
  image: string
}

export const SHOWCASE = {
  hero: {
    name: 'Chickpea Spinach Curry',
    minutes: 30,
    image: 'https://upload.wikimedia.org/wikipedia/commons/thumb/8/8e/Chana_masala.jpg/960px-Chana_masala.jpg',
  },
  login: { name: 'Shakshuka', minutes: 25, image: 'https://www.themealdb.com/images/media/meals/g373701551450225.jpg' },
  signup: { name: 'Classic Hummus', minutes: 15, image: 'https://www.themealdb.com/images/media/meals/gpon5u1763801180.jpg' },
  pancakes: { name: 'Fluffy Pancakes', minutes: 20, image: 'https://www.themealdb.com/images/media/meals/rwuyqx1511383174.jpg' },
} satisfies Record<string, Showcase>
