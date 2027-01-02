import { expect, test, type Page } from '@playwright/test';

const ADDRESS = process.env.PAGE_ADDRESS!;

// Everyone and everything in here is made up.
const LETTER = `Write a short, polite reply to this customer. Say we are checking it and will call back today.

My name is Bilal Ahmed, CNIC 35202-0000000-0. Your shop charged my card twice on Friday. Please call me on 0300-0000000. I live at House 12, Street 4, F-10/2, Islamabad.`;

const OTHERS = [
  {
    language: 'Roman Urdu',
    text: 'Ayesha Khan ko ek chhota sa message likh do ke kiraya Friday tak de dein. Mera number 0300-0000000 hai, woh bhi likh dena.',
    details: ['Ayesha Khan', '0300-0000000'],
  },
  {
    language: 'Urdu',
    text: 'عائشہ خان کو ایک مختصر پیغام لکھیں کہ کرایہ جمعے تک دے دیں۔ میرا نمبر 0300-0000000 بھی لکھیں۔',
    details: ['عائشہ خان', '0300-0000000'],
  },
];

async function hide(page: Page, text: string, details: string[]) {
  await page.goto(ADDRESS);
  await page.getByRole('textbox').fill(text);
  await page.waitForTimeout(1500);
  await page.getByRole('button', { name: 'Hide the details' }).click();
  const sent = page.getByTestId('sent');
  await expect(sent).toBeVisible({ timeout: 60_000 });
  for (const detail of details) await expect(sent).not.toContainText(detail);
}

async function ask(page: Page) {
  const button = page.getByRole('button', { name: 'Ask the AI on this computer' });
  await button.evaluate((one) => one.scrollIntoView({ behavior: 'smooth', block: 'center' }));
  await page.waitForTimeout(1500);
  await button.click();
  await expect(page.getByRole('button', { name: 'Copy the answer' })).toBeVisible({ timeout: 240_000 });
  const answer = page.getByTestId('answer');
  // A label left over would mean the model changed it and the detail never came back.
  await expect(answer).not.toContainText(/\[[A-Z]+_\d+\]/);
  return answer;
}

test('a letter in English, from paste to answer', async ({ page }) => {
  await hide(page, LETTER, ['Bilal', 'Ahmed', '35202', '0300-0000000', 'House 12', 'Islamabad']);
  await expect(page.getByTestId('sent')).toContainText('Your shop charged my card twice');
  await page.waitForTimeout(3500);
  const answer = await ask(page);
  await expect(answer).toContainText('Bilal Ahmed');
  await page.waitForTimeout(3500);
  await page.screenshot({ path: 'real-results/page.png', fullPage: true });
});

for (const { language, text, details } of OTHERS) {
  test(`a message in ${language}`, async ({ page }) => {
    await hide(page, text, details);
    console.log(`${language}:\n${await (await ask(page)).innerText()}\n`);
  });
}
