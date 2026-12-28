CREATE TABLE characters(chara_id INTEGER PRIMARY KEY, name_jp TEXT, name_zh TEXT,
  uma_card_count INT, support_card_count INT, event_count INT);

CREATE TABLE event_hint_candidates(
        story_id INT, card_id INT, chara_id INT, title_jp TEXT, choice_index INT,
        branch TEXT, skill_jp TEXT, skill_zh TEXT, hint_lv INT, kind TEXT,
        source_name TEXT, source_url TEXT, server TEXT, confidence TEXT, fetched_at TEXT);

CREATE TABLE event_reward_candidates(
        story_id INT, chara_id INT, title_jp TEXT, choice_index INT, choice_jp TEXT,
        branch TEXT, rewards_jp TEXT, rewards_zh TEXT, source_name TEXT, source_url TEXT,
        server TEXT, confidence TEXT, fetched_at TEXT,
        scenario_jp TEXT, scenario_zh TEXT, card_id INT, choice_known INT);

CREATE TABLE events(story_id INT, chara_id INT, owner_type TEXT, title_jp TEXT,
  reward_status TEXT);

CREATE TABLE hidden_event_candidates(
        chara_id INT, chara_jp TEXT, title_jp TEXT, condition_jp TEXT, branch TEXT,
        rewards_jp TEXT, source_name TEXT, source_url TEXT, server TEXT,
        confidence TEXT, fetched_at TEXT);

CREATE TABLE hidden_events(chara_id INT, event_jp TEXT, condition_zh TEXT, rewards_zh TEXT,
  confidence TEXT);

CREATE TABLE reward_alignment(
        candidate_rowid INT, story_id INT, status TEXT, block_index INT,
        clip_index INT, prompt_index INT, choice_index INT,
        choice_jp_aligned TEXT, prompt_speaker_jp TEXT, prompt_jp TEXT,
        title_match INT, detail TEXT,
        PRIMARY KEY(candidate_rowid, status, block_index, clip_index, choice_index));

CREATE TABLE rival_full(rival_row_id INT PRIMARY KEY, chara_id INT, chara_jp TEXT,
  turn INT, race_program_id INT, race_jp TEXT, month INT, half INT,
  rival_chara_id INT, rival_jp TEXT, npc_id INT, skill_set_id INT,
  speed INT, stamina INT, pow INT, guts INT, wiz INT,
  motivation_min INT, motivation_max INT, condition_type INT,
  rival_flag_id INT, frame_order INT, npc_skills TEXT, skill_count INT, mob_id INT);

CREATE TABLE rival_skills(rival_row_id INT, chara_id INT, turn INT,
  race_program_id INT, rival_chara_id INT, npc_id INT, skill_set_id INT,
  skill_id INT, skill_jp TEXT, skill_level INT, rarity INT, desc_jp TEXT);

CREATE TABLE rivals(chara_id INT, turn INT, rival_jp TEXT, npc_skills TEXT, reward_note TEXT);

CREATE TABLE story_cdn_events(
        story_id INT PRIMARY KEY, title_jp TEXT, text_lines INT, prompt_count INT,
        bundle_name TEXT, source TEXT);

CREATE TABLE story_choices(
        story_id INT, prompt_index INT, speaker_jp TEXT, prompt_jp TEXT,
        choice_index INT, choice_jp TEXT, next_block INT,
        difference_type INT, difference_flag INT);

CREATE TABLE story_line_choices(
        story_id INT, block_index INT, clip_index INT, prompt_index INT,
        choice_index INT, choice_jp TEXT, next_block INT,
        loop_exit_next_block INT, difference_type INT, difference_flag INT,
        PRIMARY KEY(story_id, block_index, clip_index, choice_index));

CREATE TABLE story_lines(
        story_id INT, block_index INT, clip_index INT, line_index INT,
        prompt_index INT, speaker_jp TEXT, text_jp TEXT, chara_id INT,
        text_type INT, next_block INT, difference_type INT,
        difference_flag INT, is_choice_prompt INT,
        PRIMARY KEY(story_id, block_index, clip_index));

CREATE TABLE support_cards(support_card_id INT PRIMARY KEY, chara_id INT, name_jp TEXT,
  rarity TEXT, command_zh TEXT);

CREATE TABLE support_hints(support_card_id INT, slot TEXT, gain TEXT, value TEXT);

CREATE TABLE target_races(chara_id INT, turn INT, race_name_jp TEXT, condition_zh TEXT,
  fan_1st INT, reward_note TEXT);

CREATE TABLE uma_cards(card_id INT PRIMARY KEY, chara_id INT, card_name_jp TEXT, rarity INT);

CREATE TABLE uma_skills(card_id INT, kind TEXT, skill_name_jp TEXT, cost TEXT);

CREATE INDEX idx_ehc_skill ON event_hint_candidates(skill_jp);

CREATE INDEX idx_ehc_story ON event_hint_candidates(story_id);

CREATE INDEX idx_erc_story ON event_reward_candidates(story_id);

CREATE INDEX idx_erc_title ON event_reward_candidates(title_jp);

CREATE INDEX idx_events_chara ON events(chara_id);

CREATE INDEX idx_events_title ON events(title_jp);

CREATE INDEX idx_reward_alignment_story ON reward_alignment(story_id);

CREATE INDEX idx_rival_full_chara ON rival_full(chara_id,turn);

CREATE INDEX idx_rival_skills_chara ON rival_skills(chara_id);

CREATE INDEX idx_rival_skills_skill ON rival_skills(skill_jp);

CREATE INDEX idx_story_choices_story ON story_choices(story_id);

CREATE INDEX idx_story_choices_text ON story_choices(choice_jp);

CREATE INDEX idx_story_line_choices_text ON story_line_choices(choice_jp);

CREATE INDEX idx_story_lines_story ON story_lines(story_id, line_index);

CREATE INDEX idx_sup_hints_gain ON support_hints(gain);

CREATE INDEX idx_uma_skills_name ON uma_skills(skill_name_jp);
