async (page) => {
  await page.getByRole('tab', { name: 'Research', exact: true }).click();
  await page.getByRole('textbox', { name: 'Research question' }).fill('Who directed [Titanic]?');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
}
