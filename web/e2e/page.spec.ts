import { expect, test, type Page } from '@playwright/test';

const TEXT = 'Remind Ayesha Khan 😀 about the rent.\nMy number: 0300-0000000\n\nعائشہ خان کا نمبر 0300-0000000 ہے۔';
let complaints: string[];

test.beforeEach(({ page }) => {
  complaints = [];
  // Anything the security policy blocks is reported here too.
  page.on('console', (message) => message.type() === 'error' && complaints.push(message.text()));
  page.on('pageerror', (error) => complaints.push(error.message));
});
test.afterEach(() => expect(complaints).toEqual([]));

async function hide(page: Page) {
  await page.goto('/#token=e2e-token');
  await page.getByRole('textbox').fill(TEXT);
  await page.getByRole('button', { name: 'Hide the details' }).click();
  await expect(page.getByTestId('sent')).toContainText('[PERSON_1]');
}

test('hides, corrects, asks and restores', async ({ page }, info) => {
  await hide(page);
  await expect(page).toHaveURL('/');
  await expect(page.getByTestId('sent')).toContainText('My number: [PHONE_1]');
  await expect(page.locator('.found')).toHaveText(['Ayesha Khan', '0300-0000000', 'عائشہ خان', '0300-0000000']);

  await page.getByRole('button', { name: 'Ask the AI on this computer' }).click();
  await expect(page.getByRole('button', { name: 'Copy the answer' })).toBeVisible();
  await expect(page.getByTestId('answer')).toHaveText('<b>Dear</b> Ayesha Khan,\ncall 0300-0000000 on Friday.');
  await page.screenshot({ path: `test-results/${info.project.name}.png`, fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);

  await page.getByText('Remind', { exact: false }).first().dblclick({ position: { x: 20, y: 12 } });
  await expect(page.getByLabel(/Missed something/)).toHaveValue('Remind');
  await page.getByLabel('It is a').selectOption('Something else');
  await page.getByRole('button', { name: 'Hide it too' }).click();
  await expect(page.getByTestId('sent')).toContainText('[DETAIL_1] [PERSON_1]');
  await page.getByRole('button', { name: "Don't hide 0300-0000000" }).click();
  await expect(page.getByTestId('sent')).toContainText('My number: 0300-0000000');
});

test('Urdu lines start on the right, with the number the right way round', async ({ page }) => {
  await hide(page);
  for (const panel of [page.locator('[data-original]'), page.getByTestId('sent')]) {
    const line = panel.locator('p').last();
    const [box, first] = [(await line.boundingBox())!, (await line.locator('bdi').first().boundingBox())!];
    expect(box.x + box.width - (first.x + first.width)).toBeLessThan(4);
    expect(await line.locator('bdi').last().evaluate((one) => getComputedStyle(one).direction)).toBe('ltr');
  }
});

test('works with the keyboard only', async ({ page }) => {
  await page.goto('/#token=e2e-token');
  await expect(page.getByRole('textbox')).toBeVisible();
  await page.keyboard.press('Tab');
  await page.keyboard.type('call 0300-0000000');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('sent')).toHaveText('call [PHONE_1]');
});

test('survives a reload, and refuses without the token', async ({ page, context }) => {
  await hide(page);
  await page.reload();
  await expect(page.getByRole('textbox')).toBeVisible();
  const other = await context.newPage();
  await other.goto('/');
  await expect(other.getByText('Open it from the terminal')).toBeVisible();
});
