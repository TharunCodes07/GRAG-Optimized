async (page) => {
  await page.getByRole('button', { name: 'Connections and settings' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Groq', exact: true }).click();
  if (!(await dialog.getByLabel('Groq API key').count())) throw new Error('Groq key control missing');
  await dialog.getByRole('button', { name: 'Gemini', exact: true }).click();
  if (!(await dialog.getByLabel('Gemini API key').count())) throw new Error('Gemini key control missing');
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Pause animations', exact: true }).click();
  if (await page.locator('animateMotion').count()) throw new Error('Particle animation did not pause');
  await page.getByRole('button', { name: 'Fit network', exact: true }).click();
  await page.getByRole('tab', { name: 'Research', exact: true }).click();
  await page.getByRole('tab', { name: 'Saved results', exact: true }).click();
  await page.getByRole('heading', { name: 'Latency comparison', exact: true }).waitFor();
  if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)) throw new Error('Mobile horizontal overflow');
}
