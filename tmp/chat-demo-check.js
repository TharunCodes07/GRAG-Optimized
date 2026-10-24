async (page) => {
  await page.getByRole('tab', { name: 'Demo chat', exact: true }).click();
  await page.getByRole('textbox', { name: 'Chat message' }).fill('Who directed [Inception]?');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await page.getByRole('button', { name: 'Send message', exact: true }).waitFor({ state: 'visible', timeout: 60000 });
}
