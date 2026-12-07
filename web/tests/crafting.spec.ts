import { expect, test, type Page } from '@playwright/test';
import type { BrewPreview } from '../src/api/client';

const builder = (page: Page) => page.getByRole('region', { name: 'Recipe Builder tool' });
const preview = (page: Page) => page.getByRole('region', { name: 'Brew preview' });
const library = (page: Page) => page.getByRole('region', { name: 'Saved Recipes tool' });
const tools = (page: Page) => page.getByRole('navigation', { name: 'Workspace tools' });
const brewPage = (page: Page, name: string) => builder(page).getByRole('tab', { name, exact: true });

async function selectRetort(page: Page, tier: string) {
  await brewPage(page, 'Configuration').click();
  await builder(page).getByRole('combobox', { name: 'Retort', exact: true }).selectOption(tier);
  await brewPage(page, 'Brew').click();
}

async function addFromFinder(page: Page, name: string) {
  const finder = page.getByRole('region', { name: 'Ingredient tool' });
  await finder.locator('.ingredients').getByRole('button', { name: new RegExp(name) }).click();
  await finder.getByRole('button', { name: 'Add to Brew' }).click();
}

async function clickGraphNode(page: Page, id: string, multi = false) {
  const { x, y } = await page.evaluate((id) => window.graphProbe!.point(id), id);
  if (multi) await page.keyboard.down('Control');
  await page.mouse.click(x, y);
  if (multi) await page.keyboard.up('Control');
}

test('saves, compares, loads, forks, and overwrites a brew explicitly', async ({ page }, info) => {
  await page.goto('http://127.0.0.1:4276');
  await page.getByRole('checkbox', { name: 'Link ingredient selections' }).uncheck();
  const finder = page.getByRole('region', { name: 'Ingredient tool' });
  await finder.locator('.ingredients').getByRole('button', { name: /Fixture Apple/ }).click();
  await expect(builder(page)).toHaveCount(0);
  const add = finder.getByRole('button', { name: 'Add to Brew' });
  await add.focus();
  await add.press('Enter');
  await expect(builder(page)).toBeVisible();
  await expect(add).toBeDisabled();
  await expect(add).toBeFocused();
  await expect(preview(page)).toContainText('requires Master');
  await addFromFinder(page, 'Fixture Clover');
  await expect(preview(page)).toContainText('Duration 22s');
  const name = builder(page).getByRole('textbox', { name: 'Potion name' });
  await expect(name).toHaveAttribute('placeholder', 'Potion of Restore Fatigue');
  await name.fill('First pass');
  await builder(page).getByRole('button', { name: 'Save as New' }).click();
  await expect(builder(page)).toContainText('Saved First pass.');

  await tools(page).getByRole('button', { name: 'Saved Recipes' }).click();
  const first = library(page).locator('.recipe-list').getByRole('button', { name: /First pass/ });
  await first.hover();
  await expect(page.getByRole('tooltip')).toContainText('Duration 22s');
  await first.click();
  await expect(page.getByRole('tooltip')).toHaveCount(0);
  const savedDetails = library(page).getByRole('region', { name: 'Selected recipe details' });
  await expect(savedDetails).toContainText('Duration 22s');
  const recipeList = library(page).getByRole('region', { name: 'Recipe list', exact: true });
  const detailHandle = savedDetails.getByRole('button', { name: 'Reorder Selected recipe details' });
  const offset = async (axis: 'x' | 'y') => (await savedDetails.boundingBox())![axis] - (await recipeList.boundingBox())![axis];
  await expect.poll(() => offset('x')).toBeGreaterThan(85);
  expect(await offset('y')).toBe(0);
  await detailHandle.press('ArrowDown');
  await expect(detailHandle).toBeFocused();
  await expect.poll(() => offset('y')).toBeGreaterThan(0);
  await detailHandle.press('ArrowUp');
  await expect.poll(() => offset('y')).toBeLessThan(0);
  await detailHandle.press('ArrowLeft');
  await expect.poll(() => offset('x')).toBeLessThan(0);
  expect(await offset('y')).toBe(0);
  await detailHandle.press('ArrowRight');
  await expect.poll(() => offset('x')).toBeGreaterThan(85);
  await expect(first).toHaveAttribute('aria-pressed', 'true');
  await page.screenshot({ path: info.outputPath('saved-recipes-side-by-side.png') });
  const detailsToggle = savedDetails.getByRole('button', { name: 'Details: First pass' });
  await detailsToggle.click();
  await expect(savedDetails.getByRole('button', { name: 'Load to Brew' })).toBeHidden();
  await first.hover();
  await expect(page.getByRole('tooltip')).toContainText('Duration 22s');
  await detailsToggle.click();
  await expect(page.getByRole('tooltip')).toHaveCount(0);
  const retort = builder(page).getByRole('combobox', { name: 'Retort', exact: true });
  await selectRetort(page, '50');
  await expect(preview(page)).toContainText('Duration 45s');
  await expect(savedDetails).toContainText('Duration 22s');
  await name.fill('Second pass');
  await builder(page).getByRole('button', { name: 'Save as New' }).click();
  const second = library(page).locator('.recipe-list').getByRole('button', { name: /Second pass/ });
  await expect(second).toBeVisible();
  await expect(savedDetails).toContainText('Duration 22s');
  await second.hover();
  await expect(page.getByRole('tooltip')).toContainText('Duration 45s');

  // B was last saved, but the current name targets A.
  await name.fill('First pass');
  await selectRetort(page, '25');
  await expect(preview(page)).toContainText('Duration 35s');
  await builder(page).getByRole('button', { name: 'Save as New' }).click();
  await expect(builder(page).getByRole('alert')).toContainText('already exists');
  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toBe('Overwrite “First pass”?');
    await dialog.accept();
  });
  const overwrite = builder(page).getByRole('button', { name: 'Overwrite', exact: true });
  await overwrite.click();
  await expect(savedDetails).toContainText('Duration 35s');

  await selectRetort(page, '100');
  page.once('dialog', (dialog) => dialog.dismiss());
  await savedDetails.getByRole('button', { name: 'Load to Brew' }).click();
  await brewPage(page, 'Configuration').click();
  await expect(retort).toHaveValue('100');
  page.once('dialog', (dialog) => dialog.accept());
  await savedDetails.getByRole('button', { name: 'Load to Brew' }).click();
  await expect(brewPage(page, 'Brew')).toHaveAttribute('aria-selected', 'true');
  await brewPage(page, 'Configuration').click();
  await expect(retort).toHaveValue('25');
  await brewPage(page, 'Brew').click();
  await expect(name).toHaveValue('First pass');
  await expect(preview(page)).toContainText('Duration 35s');

  await page.getByRole('tab', { name: 'Recipe Builder' }).getByRole('button', { name: /close/i }).click();
  await tools(page).getByRole('button', { name: 'Recipe Builder' }).click();
  await expect(preview(page)).toContainText('Duration 35s');
  await second.click(); // The selection in the library is not the fallback target.
  await name.fill('Revised first');
  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toBe('Overwrite “First pass” and rename it to “Revised first”?');
    await dialog.accept();
  });
  await overwrite.click();
  await expect(builder(page)).toContainText('Updated Revised first.');
  const renamed = library(page).locator('.recipe-list').getByRole('button', { name: /Revised first/ });
  await expect(renamed).toBeVisible();
  await expect(first).toHaveCount(0);
  await expect(savedDetails).toContainText('Duration 45s');
  const deleteRecipe = savedDetails.getByRole('button', { name: 'Delete recipe' });
  page.once('dialog', (dialog) => dialog.dismiss());
  await deleteRecipe.click();
  await expect(second).toBeVisible();
  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toContain('Delete “Second pass”');
    await dialog.accept();
  });
  await deleteRecipe.click();
  await expect(second).toHaveCount(0);
  await page.reload();
  await tools(page).getByRole('button', { name: 'Saved Recipes' }).click();
  await expect(renamed).toBeVisible();
  await expect(second).toHaveCount(0);
  await renamed.click();
  await expect(savedDetails).toContainText('Duration 35s');
  await tools(page).getByRole('button', { name: 'Recipe Builder' }).click();
  await expect(preview(page)).toContainText('Add ingredients');
});

test('graph sends its local picks, not linked highlights, as an atomic batch', async ({ page }) => {
  await page.goto('/');
  const graph = page.getByRole('region', { name: 'Graph tool' });
  const add = graph.getByRole('button', { name: 'Add selected to Brew' });
  const finder = page.getByRole('region', { name: 'Ingredient tool' });
  await finder.locator('.ingredients').getByRole('button', { name: /Apple .*0003365D/ }).click();
  await expect(graph).toContainText('1 selected: Apple');
  await expect(add).toBeDisabled();
  await clickGraphNode(page, '00033674', true); // Flour only, not the linked Apple.
  await expect(graph).toContainText('1 selected: Flour');
  await clickGraphNode(page, '0003365D', true);
  await expect(graph).toContainText('2 selected: Flour, Apple');
  await add.click();
  await expect(builder(page).getByRole('list', { name: 'Brew ingredients' })).toContainText('Flour');
  await expect(preview(page)).toContainText('Duration 22s');
  await expect(add).toBeDisabled();
});

test('slow previews do not overwrite the result of newer settings', async ({ page }) => {
  await page.goto('http://127.0.0.1:4276');
  await addFromFinder(page, 'Fixture Apple');
  await addFromFinder(page, 'Fixture Clover');
  await expect(preview(page)).toContainText('Duration 22s');
  let release!: () => void;
  const hold = new Promise<void>((resolve) => { release = resolve; });
  let sent!: () => void;
  const slowRequest = new Promise<void>((resolve) => { sent = resolve; });
  await page.route('**/api/v1/brew-preview', async (route) => {
    if (route.request().postDataJSON().settings.retort !== 25) return route.continue();
    const response = await route.fetch();
    sent();
    await hold;
    await route.fulfill({ response }).catch(() => {}); // The superseded browser request can be gone.
  });
  try {
    await selectRetort(page, '25');
    await slowRequest;
    await expect(preview(page)).toContainText('Calculating preview…');
    await expect(builder(page).getByRole('button', { name: 'Save as New' })).toBeDisabled();
    await selectRetort(page, '50');
    await expect(preview(page)).toContainText('Duration 45s');
  } finally {
    release();
  }
  await page.unrouteAll({ behavior: 'wait' });
  await expect(preview(page)).toContainText('Duration 45s');
});

test('explains a missing Configuration endpoint and recovers with a current server', async ({ page }) => {
  await page.goto('http://127.0.0.1:4276');
  await tools(page).getByRole('button', { name: 'Recipe Builder' }).click();
  const route = '**/api/v1/brew-setup';
  await page.route(route, (request) => request.fulfill({ status: 404, json: { detail: 'Not Found' } }));
  await brewPage(page, 'Configuration').click();
  const setup = builder(page).getByRole('region', { name: 'Calculated setup' });
  await expect(setup.getByRole('alert')).toContainText('Restart python -m gui_server');
  await page.unroute(route);
  await brewPage(page, 'Brew').click();
  await brewPage(page, 'Configuration').click();
  await expect(setup).toContainText('Effective Alchemy: 50');
});

test('keeps setup in one dock, shares ingredients across brew tabs, and packs the preview', async ({ page }, info) => {
  await page.goto('http://127.0.0.1:4276');
  await tools(page).getByRole('button', { name: 'Recipe Builder' }).click();
  await expect(builder(page).getByRole('searchbox')).toHaveCount(0);
  await brewPage(page, 'Brew').press('End');
  const config = builder(page).getByRole('tabpanel', { name: 'Configuration' });
  await expect(config).toContainText('Effective Alchemy: 50');
  await expect(config).toContainText('Manual effect removals: up to 1');
  await expect(config.locator('.apparatus-icon[data-tier=novice] .apparatus-rank i')).toHaveCount(1);
  await expect(preview(page)).toHaveCount(0);
  await config.getByRole('combobox', { name: 'Retort', exact: true }).selectOption('100');
  await expect(config.locator('.apparatus-icon[data-tier=master] .apparatus-rank i')).toHaveCount(5);
  await expect(config.getByRole('region', { name: 'Calculated setup' })).toContainText('Effective Alchemy: 50');
  await page.screenshot({ path: info.outputPath('brew-configuration.png') });

  const previewRoute = '**/api/v1/brew-preview';
  await page.route(previewRoute, async (route) => {
    const response = await route.fetch();
    if (!response.ok()) return route.fulfill({ response });
    const result: BrewPreview = await response.json();
    if (result.mode === 'full' && result.effects.length) {
      Object.assign(result.effects[0], { magnitude: 123, duration: 456 });
    }
    await route.fulfill({ response, json: result });
  });
  await addFromFinder(page, 'Fixture Apple');
  await addFromFinder(page, 'Fixture Barley');
  await expect(brewPage(page, 'Brew')).toHaveAttribute('aria-selected', 'true');
  const slots = builder(page).getByRole('list', { name: 'Brew ingredients' });
  const name = builder(page).getByRole('textbox', { name: 'Potion name' });
  const save = builder(page).getByRole('button', { name: 'Save as New' });
  const position = async (locator: typeof save) => (await locator.boundingBox())!;
  const nameBox = await position(name);
  const slotBox = await position(slots);
  expect(nameBox.y).toBeLessThan(slotBox.y);
  expect(nameBox.x + nameBox.width).toBeCloseTo(slotBox.x + slotBox.width, 0);
  expect((await position(save)).x).toBeGreaterThan(slotBox.x + slotBox.width - 1);
  expect((await position(preview(page))).y).toBeGreaterThan(slotBox.y + slotBox.height);
  const effects = preview(page).getByRole('list', { name: 'Resulting effects' }).getByRole('listitem');
  await expect(effects).toHaveCount(2);
  const first = await position(effects.first());
  const second = await position(effects.last());
  expect(second.y).toBe(first.y);
  expect(second.x).toBeGreaterThan(first.x);
  await expect(preview(page)).not.toContainText(/slot \d|not live-game validated|Effective Alchemy|Manual removal limit|Yields/);
  await expect(builder(page).getByRole('spinbutton')).toHaveCount(0);
  await page.screenshot({ path: info.outputPath('compact-brew.png') });

  async function widen(target: number) {
    const at = await position(builder(page));
    const boxes = await Promise.all((await page.locator('.dv-sash.dv-enabled').all()).map((sash) => sash.boundingBox()));
    const sash = boxes.find((box) => box && box.height > 50 && Math.abs(box.x + box.width / 2 - at.x) < 8)!;
    const x = sash.x + sash.width / 2;
    const y = sash.y + sash.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x - (target - at.width), y, { steps: 8 });
    await page.mouse.up();
    await expect.poll(async () => (await position(builder(page))).width).toBeGreaterThan(target - 10);
  }
  await widen(457);
  const rightPreview = await position(preview(page));
  const rightSave = await position(save);
  expect(rightPreview.x).toBeGreaterThan(rightSave.x + rightSave.width);
  expect((await position(effects.last())).y).toBeGreaterThan((await position(effects.first())).y);
  const magnitude = effects.first().getByText('Magnitude 123');
  const duration = effects.first().getByText('Duration 456s');
  expect((await position(magnitude)).y).toBe((await position(duration)).y);
  await widen(608);
  expect((await position(effects.last())).y).toBe((await position(effects.first())).y);
  await page.screenshot({ path: info.outputPath('wide-brew.png') });
  await page.unroute(previewRoute);

  await expect(builder(page).getByRole('tab')).toHaveCount(2);
  const advanced = builder(page).getByRole('region', { name: 'Advanced Brew' });
  const advancedToggle = advanced.getByRole('button', { name: 'Advanced Brew' });
  await expect(advancedToggle).toHaveAttribute('aria-expanded', 'false');
  await advancedToggle.click();
  await expect(slots).toContainText('Fixture Apple');
  await expect(slots).toContainText('Fixture Barley');
  const removeFatigue = advanced.getByRole('checkbox', { name: 'Restore Fatigue' });
  await removeFatigue.check();
  await expect(preview(page)).toContainText('Poison');
  await advancedToggle.click();
  await expect(removeFatigue).toBeHidden();
  await expect(preview(page)).toContainText('Poison');
  await brewPage(page, 'Configuration').click();
  await config.getByRole('spinbutton', { name: 'Base Alchemy' }).fill('100');
  await brewPage(page, 'Brew').click();
  await expect(preview(page)).toContainText('Yields 2 items');
});

for (const { port, second, expected } of [
  { port: 4274, second: 'Fixture Clover', expected: 'Restore Fatigue' },
  { port: 4275, second: 'Fixture Barley', expected: '2 unknown matches' },
]) {
  test(`only previews projected matches and disables the library on port ${port}`, async ({ page }) => {
    await page.goto(`http://127.0.0.1:${port}`);
    await addFromFinder(page, 'Fixture Apple');
    await addFromFinder(page, second);
    await expect(preview(page)).toContainText('Projected matches');
    await expect(preview(page)).toContainText(expected);
    if (port === 4275) await expect(preview(page)).not.toContainText('Restore Fatigue');
    await expect(preview(page)).not.toContainText('Base gold value');
    await expect(preview(page)).not.toContainText('Fixture secret harmful effect');
    await expect(builder(page).getByRole('spinbutton')).toHaveCount(0);
    await expect(tools(page).getByRole('button', { name: 'Saved Recipes' })).toBeDisabled();
  });
}
