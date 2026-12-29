# Changelog

What changed for people who use Flint. The newest changes come first.

## 29 December 2026

### Added

- A backup AI provider. Add a second key and Flint switches to it when the first can't answer
- Figures without AI. If no provider can be reached, Flint still calculates and charts the questions it recognises, and says so
- Email addresses, phone, card and ID numbers and keys are taken out of a question before it is saved or sent
- Flint corrects a reply that calls a rise a fall, and never shows its own instructions
- Clear messages instead of errors when the data, a chart, a saved chat or the settings can't be read

### Changed

- A question no longer counts towards the daily limit if no AI model could be reached
- A model that just failed isn't tried first on the next question, and no answer takes longer than about 100 seconds

## 28 December 2026

### Added

- Daily limits on questions, for each visitor and for everyone together, and a longest question of 4,000 characters
- A line on the home page that says where questions go
- Past chats in a sidebar, with rename and delete
- Edit a question and ask it again
- Flint can ask you questions first, then tailor its findings
- Replies appear as they are written, with each analysis step. They can be stopped, and carry on if you leave the page
- Suggestions while you type
- Light and dark themes, and layouts for phones and wide screens
- A monthly story, and a new infographic
- The product profile: metrics, segments and definitions in one file
- Guides, screenshots, a license and automatic tests

### Changed

- New home page and dashboard. Every dashboard card has an **Ask** button
- Pages fade from one to the next instead of jumping
- A table appears only when you ask for one
- The product and the assistant are both called Flint, with a new logo

## 26 December 2026

### Added

- A simulated music streaming app as the demo product, stored in SQLite
- Twelve analyses with charts, and a check of every reply's figures against the results
- A monthly refresh that adds the latest month
