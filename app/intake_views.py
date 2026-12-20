"""Server-rendered form and ticket intake in the same three languages as the review desk."""
from datetime import datetime
from pathlib import Path
import re

import core
import portable
import ad_labels
import intake
import leads
from intake_desk import MAP_FIELDS
import support_labels
from labels import LANGUAGES, labels
from views import MARK, h, hidden, href, page, customer

TEXT = {
    **ad_labels.TEXT,
    'multi_help': ('可多选文件，每份分别处理。','Select multiple files to process one by one.','여러 파일을 골라 하나씩 처리할 수 있습니다.'),
    'failed': ('请单独核对这个文件','Check this file separately','이 파일을 따로 확인하세요'),
    'switch': ('切换或新增账号','Switch or add account','계정 변경 또는 추가'),
    'switch_help': ('账号用小写字母开头。已有账号留空依据可调出上次填写的内容。请核对后再确认。','Start with a lowercase letter. Leave the basis blank to recall it for a saved account. Check before confirming.','영문 소문자로 시작하세요. 기존 계정은 근거를 비우면 저장된 내용을 불러옵니다. 확인 후 진행하세요.'),
    'verified': ('如提示编号多在别的账号，我已核实此来源，继续生成','I verified this source. Proceed even if more IDs match another account','다른 계정과 더 많이 일치해도 이 출처를 확인했으므로 계속 진행'),
    'other_source': ('多数编号已在这个账号，请核对','Most IDs match this other account. Check the source','다수 번호가 다음 계정에 있습니다. 출처를 확인하세요'),
    'changes_count': ('{n} 条变化','{n} changes','변경 {n}건'),
    'conflict_choice': ('已有其他修改。勾选才采用表中跟进，拒绝始终处理','Other edits found. Check to use sheet values. Refusals apply either way.','다른 변경이 있습니다. 표 내용으로 바꾸려면 선택하세요. 거부는 항상 반영됩니다.'),
    'call_row': ('第 {n} 行','Row {n}','{n}행'),
    'call_stop': ('客户拒绝，确认后排除，不再写电话','Customer refused. Confirm to exclude and omit the phone number.','고객 거부. 확인하면 제외하고 전화번호를 쓰지 않습니다.'),
    'call_possible': ('可能拒绝，确认后暂停写电话，待人工核实','Possible refusal. Confirm to hold the number for manual review.','거부 의심. 확인하면 직접 검토할 때까지 전화번호 제외'),
    'group_rows': ('{n} 行','{n} rows','{n}행'),
    'choose_group': ('看不懂的说法，按组选择本次状态。其他有效格照常写入。','Choose a status for each phrase this time. Other valid cells still apply.','이번에만 문구별 상태를 선택하세요. 다른 유효한 칸은 그대로 반영됩니다.'),
    'unchanged_cell': ('本次保留原值','Keeping current value','기존 값 유지'),
    'group_choice': ('跟进按第 {n} 组选项处理','Outcome follows group {n}','후속 상태는 {n}번 그룹 선택 적용'),
    'keep_group': ('先不改','Leave unchanged','그대로 유지'),
    'changed_id': ('身份或编号不符，本行未写入','Original fields, ID or verification changed','원본 열, 번호 또는 확인 정보 변경'),
    'invalid_note': ('备注含联系方式或格式不合要求','Contact details or invalid note','연락처 포함 또는 잘못된 메모'),
    'invalid_date': ('请用日期 YYYY-MM-DD','Use YYYY-MM-DD','YYYY-MM-DD 사용'),
    'unknown_status': ('跟进状态无法识别','Unknown outcome','알 수 없는 후속 상태'),
    'missing': ('缺少原电话表行','Missing original call sheet rows','원래 전화 목록에서 누락된 행'),
    'mixed_copies': ('请分开导回不同电话表','Return each call sheet separately','목록별로 가져오세요'),
    'skipped': ('保留工作台结果','Kept desk values','작업대 결과 유지'),
    'saved_calls': ('已更新 {updated} 条，排除 {excluded} 条','Updated {updated}, excluded {excluded}','수정 {updated}건, 제외 {excluded}건'),
    'return_help': ('仅修改跟进、跟进备注和下次联系。清空原有备注或日期也会生效。','Edit only outcome, follow-up note and next contact. Blanks clear previous notes and dates.','후속 상태와 메모, 다음 연락일만 수정하세요. 빈칸은 기존 메모와 날짜를 지웁니다.'),
    'possible_only': ('只看这批可能拒绝的行','Show only possible refusals in this upload','이번 표의 거부 의심 행만 보기'),
    'possible_list': ('查看待确认列表','Review flagged leads','확인할 리드 보기'),
    'possible_before': ('当前任务中有 {n} 条可能是拒绝，确认前不写电话。生成时还会检查上传的原表。','This task has {n} possible refusals. Their numbers stay out until confirmed. The uploaded sheet will also be checked.','이 작업의 거부 의심 {n}건은 확인 전까지 전화번호를 뺍니다. 올린 원본도 다시 확인합니다.'),
    'column_matches': ('列的对应关系','Column matches','열 연결'),
    'lead_source_id': ('编号','Lead ID','번호'),
    'lead_campaign': ('广告计划','Campaign','광고 캠페인'),
    'lead_creative': ('创意名称','Creative','광고 소재'),
    'lead_remark': ('客服备注','Staff note','상담원 메모'),
    'lead_tag': ('线索标签','Lead tag','리드 태그'),
    'lead_text': ('留言','Message','문의 내용'),
    'lead_context': ('上下文','Context','맥락'),
    'lead_region': ('地区','Region','지역'),
    'lead_language': ('语言','Language','언어'),
    'lead_published': ('时间','Time','시각'),
    'lead_permission': ('许可','Permission','허가'),
    'not_permission': ('已确认非许可列','Confirmed unrelated to permission','허가 열이 아님을 확인'),
    'advanced_mapping': ('高级选项 · 自定义列名（JSON）','Advanced · Custom columns (JSON)','고급 설정 · 열 이름 지정 (JSON)'),
    'no_headers': ('没有认出表头，可能是文件编码问题。请先另存为 CSV UTF-8。','No headers recognized. The encoding may be wrong. Save as CSV UTF-8 first.','열 이름을 인식하지 못했습니다. 인코딩 문제일 수 있으니 먼저 CSV UTF-8로 다시 저장하세요.'),
    'choose_columns': ('请确认以下列','Check these columns','다음 열을 확인하세요'),
    'pick_column': ('请选择一列','Choose a column','열 선택'),
    'pick_again': ('缺少对应列或有多个候选。请从表头中选择，再重新选择文件或粘贴表格并预览。',
                   'A column is missing or ambiguous. Choose from the headers, then reselect the file or paste the table and preview again.',
                   '맞는 열이 없거나 후보가 여러 개입니다. 머리글을 선택하고 파일을 다시 고르거나 표를 붙여 넣어 미리보세요.'),
    'pick_permission': ('请选择这一列的用途','Choose its purpose','열의 용도를 선택하세요'),
    'use_permission': ('按这一列逐行判断许可','Use for row permissions','이 열로 행별 허가 판단'),
    'ignore_permission': ('我确认这不是许可列','Not a permission column','허가 열이 아님을 확인합니다'),
    'reverse_permission': ('这些列是反着问的，写“是”表示不同意。请先在原表副本中排除拒绝或退订的行，再删除这些列并重新导出。“否”或空白也不代表同意。',
                           'These columns ask about opting out. Yes means refusal. Exclude those rows from a copy first, then remove these columns and export again. No or blank does not grant permission.',
                           '이 열은 수신 거부 여부를 묻습니다. 예는 거부를 뜻합니다. 원본 사본에서 거부한 행을 먼저 제외한 다음 해당 열을 삭제하고 다시 내보내세요. 아니요나 빈칸도 동의를 뜻하지 않습니다.'),
    'leads': ('广告线索表','Lead sheet','광고 리드 표'),
    'lead_help': ('把允许本机处理的 XLSX、CSV 或 TSV 拖入文件框。仅留联系方式摘要。先预览再确认许可。',
                  'Drop an authorized XLSX, CSV or TSV on the file input. Only keyed contact digests are kept. Check permission after preview.',
                  '로컬 처리가 허용된 XLSX, CSV 또는 TSV를 파일 입력란에 끌어 놓으세요. 연락처는 키 기반 요약값만 보관합니다. 미리보기 후 허가를 확인하세요.'),
    'offset': ('本地时间的 UTC 偏移（选填）','UTC offset for local times (optional)','현지 시각의 UTC 오프셋 (선택)'),
    'omitted_times': ('时间无效或不完整，以下行不保存时间','Invalid or incomplete times omitted on rows','시각이 잘못되었거나 불완전해 생략한 행'),
    'skipped_times': ('缺少 UTC 偏移，以下行不保存时间','No UTC offset. Times omitted on rows','UTC 오프셋이 없어 시각을 생략한 행'),
    'unnamed_column': ('第 {column} 列有数据却没有标题，请补上标题或移除这一列。',
                       'Column {column} contains data. Add a header or remove the column.',
                       '{column}열에 값이 있습니다. 머리글을 입력하거나 열을 삭제하세요.'),
    'empty_columns': ('已忽略的空列序号','Empty columns ignored by position','제외된 빈 열 번호'),
    'blank_rows': ('忽略空白行','Blank rows ignored','무시한 빈 행'),
    'boolean_columns': ('已忽略以下是/否列，请确认与是否同意无关','Ignored yes/no columns. Check that they are unrelated to permission.',
                        '제외한 예/아니요 열이 동의 여부와 무관한지 확인하세요'),
    'dropped': ('已忽略的列','Dropped columns','제외한 열'),
    'cleaned': ('联系方式已替换 · {n} 行','Contacts replaced · {n} rows','연락처 대체 · {n}행'),
    'check_contacts': ('识别可能遗漏，请逐行检查原表。','Detection can miss details. Check the original rows.','누락이 있을 수 있으니 원본을 행별로 확인하세요.'),
    'warn_contacts': ('以下行可能含社交账号，未替换','Possible social handles left unchanged on rows','소셜 계정이 있을 수 있는 행입니다. 원문은 그대로입니다.'),
    'per_row': ('按每行许可处理','Using each row’s permission','각 행의 허가 적용'),
    'batch_needed': ('缺少许可列，写入前须整批确认。','No permission column. Confirm the batch before saving.','허가 열이 없어 저장 전 전체 확인이 필요합니다.'),
    'batch_check': ('我已核实本批每一行均获准在本机审核。','I verified permission for local review of every row in this batch.','모든 행에 대해 로컬 검토 허가를 확인했습니다.'),
    'save_csv_utf8': ('请在表格软件中另存为 CSV UTF-8（带 BOM）。','Save as CSV UTF-8 with BOM in your spreadsheet application.','스프레드시트에서 CSV UTF-8(BOM 포함)로 다시 저장하세요.'),
    'bad_headers': ('请按下方实际列名填写 JSON 映射，每个字段选一列。重名列请先改名。',
                    'Map each field to one listed header in JSON. Rename identical headers first.',
                    '아래 실제 열 이름으로 필드마다 한 열을 JSON에 지정하세요. 같은 이름은 먼저 바꾸세요.'),
    'private_column': ('请从映射中移除身份或联系方式列。','Remove identity and contact columns from the mapping.','매핑에서 신원 및 연락처 열을 제거하세요.'),
    'split_sheet': ('共 {received} 行。每份最多 {limit} 行，表格保留表头，JSON 拆成独立数组，先处理撤回和拒绝。',
                    '{received} rows. Split into up to {limit} rows per file. Repeat table headers or use separate JSON arrays. Process holds first.',
                    '총 {received}행입니다. 파일당 {limit}행 이하로 나누세요. 표 머리글은 유지하고 JSON은 별도 배열로 나눠 철회와 거절부터 처리하세요.'),
    'scientific_reference': ('编号显示为科学计数法，可能已丢失数字。请在原表将编号列设为文本后重新导出。',
                             'This ID may have lost digits in scientific notation. Set the original ID column to text and export again.',
                             '번호가 지수 표기여서 숫자가 손실됐을 수 있습니다. 원본 번호 열을 텍스트로 설정하고 다시 내보내세요.'),
    'phone_reference': ('编号像电话号码，请改用原始线索编号。','This looks like a phone number. Use the original lead ID.','전화번호로 보입니다. 원래 리드 번호를 사용하세요.'),
    'invalid_offset': ('请填 +09:00 这样的偏移或留空。','Enter an offset such as +09:00 or leave blank.','+09:00 형식으로 입력하거나 비워 두세요.'),
    'invalid_reference': ('请检查编号格式。线索编号限 1–64 位英文字母、数字、点、下划线或连字符，并以字母或数字开头。严格表单只允许小写、数字、下划线和连字符。',
                          'Check the ID. Lead sheets allow 1–64 letters, digits, dots, underscores or hyphens. Start with a letter or digit. Strict forms require lowercase and exclude dots.',
                          '번호 형식을 확인하세요. 리드 표는 영문자, 숫자, 점, 밑줄, 하이픈 1~64자이고 첫 글자는 영문자나 숫자입니다. 기존 양식은 영문 소문자만 쓰고 점은 제외하세요.'),
    'invalid_time': ('请检查日期和时区，例如 2026-12-18T10:20:31+09:00。',
                     'Check the date and offset, e.g. 2026-12-18T10:20:31+09:00.',
                     '날짜와 시차를 확인하세요. 예시 2026-12-18T10:20:31+09:00.'),
    'plan_missing_text': ('没有留言，跳过','No message, skipped','메시지가 없어 제외'),
    'missing_text_rows': ('没有留言 {n} 行','{n} rows without messages','메시지 없는 {n}행'),
    'missing_text': ('请为获准行填写留言正文。','Add message text for each permitted row.','허가된 행마다 문의 본문을 입력하세요.'),
    'invalid_sheet_header': ('请保留 1–128 列，每列写一个非空标题，最多 100 字。',
                             'Use 1–128 columns with a nonblank header of up to 100 characters each.',
                             '열은 1~128개로 하고 각 머리글은 빈칸 없이 100자 이내로 입력하세요.'),
    'bad_mapping': ('请用双引号填写 JSON 映射，每个字段只写一次。','Use a JSON object with double quotes and unique keys.','JSON 매핑에 큰따옴표를 사용하고 키는 한 번씩만 쓰세요.'),
    'invalid_csv': ('请核对分隔符、引号和每行列数。','Check delimiters, quotes and cell counts.','구분 기호, 따옴표와 열 수를 확인하세요.'),
    'invalid_permission': ('许可请用 allowed、declined、withdrawn 或 unknown。','Use allowed, declined, withdrawn or unknown.','allowed, declined, withdrawn 또는 unknown을 사용하세요.'),
    'step1': ('选择表单','Choose input','양식 선택'),
    'step2': ('核对变更','Check changes','변경 확인'),
    'step3': ('处理结果','Result','처리 결과'),
    'queue': ('审核列表 · {n}','Review queue · {n}','검토 목록 · {n}'),
    'basis_label': ('处理依据','Permission basis','처리 근거'),
    'source_tag': ('来源标识','Local source','로컬 출처'),
    'choose': ('导入获准使用的询问','Import permitted inquiries','허가된 문의 가져오기'),
    'demo_heading': ('从一批询问开始','Start with a batch of inquiries','문의 묶음으로 시작하기'),
    'intro': ('选择本机文件或粘贴表格，二选一。仅使用已清理的非个人资料，先移除联系方式和额外列。',
              'Choose a local file or paste a table. Use permitted non-personal data only. Remove contact details and extra columns first.',
              '로컬 파일 또는 표 붙여넣기 중 하나를 선택하세요. 허가된 비개인 자료만 사용하고 연락처와 불필요한 열은 미리 제거하세요.'),
    'sample_intro': ('用两份虚构表单练习导入和撤回。确认前不会写入，关闭演示后重置。',
                     'Try importing and withdrawing with two synthetic files. Changes require confirmation and reset on exit.',
                     '가상 파일 두 개로 가져오기와 철회를 실습합니다. 확인해야 적용되며 종료 시 초기화됩니다.'),
    'inquiries': ('询问表单','Inquiry export','문의 양식'),
    'withdrawals': ('撤回清单','Withdrawal list','철회 목록'),
    'sample_one': ('13 行 · 中英韩三种语言，含重复、拒绝和许可不明的记录。',
                   '13 rows in three languages, including duplicates, refusals and unclear permissions.',
                   '세 언어로 작성한 13행입니다. 중복, 거절, 허가 불명 사례가 포함됩니다.'),
    'sample_two': ('先导入询问表单，再核对 g2 和 l1 的撤回范围。',
                   'Import the inquiries first, then check withdrawals for g2 and l1.',
                   '문의 양식을 먼저 가져온 뒤 g2와 l1의 철회 범위를 확인하세요.'),
    'sample_preview': ('预览这批数据','Preview batch','묶음 미리보기'),
    'local_file': ('选择文件','Select file','파일 선택'),
    'paste': ('或粘贴数据','Or paste data','또는 자료 붙여넣기'),
    'paste_hint': ('包含表头。表格软件复制的内容请选择 TSV。','Include the header. Choose TSV for spreadsheet cells.','열 이름도 포함하세요. 스프레드시트에서 복사할 때는 TSV를 선택합니다.'),
    'format': ('格式','Format','형식'),
    'limits': ('UTF-8 · 最大 1 MiB · 最多 500 行','UTF-8 · 1 MiB · up to 500 rows','UTF-8 · 최대 1 MiB · 500행'),
    'mapping': ('自定义表头映射（JSON）','Custom column names (JSON)','열 이름 매핑 (JSON)'),
    'permission_check': ('我已核实数据用途与许可，且文件不含个人信息。','I verified the permitted use and removed personal information.','사용 목적과 허가를 확인하고 개인 정보를 제거했습니다.'),
    'instructions': ('字段与许可','Fields and permission','필드 및 허가'),
    'required_fields': ('记录编号和许可必填。获准行另需询问正文。','A reference and permission are required. Allowed rows also need inquiry text.','번호와 허가 열이 필수입니다. 허가된 행에는 문의 내용도 필요합니다.'),
    'allowed': ('允许本地审核','Local review allowed','로컬 검토 허가'),
    'declined': ('明确拒绝','Declined','거절'),
    'unknown': ('许可不明，跳过','Unknown, skip','허가 불명, 제외'),
    'withdrawn': ('撤回','Withdrawn','철회'),
    'withheld': ('编号已受限','Reference held','번호 차단됨'),
    'hold_help': ('拒绝和撤回按任务、来源和编号生效，优先于允许。','Refusals and withdrawals take precedence for this task, source and reference.','거절과 철회는 이 작업, 출처, 번호에서 허용보다 우선합니다.'),
    'review_changes': ('确认范围','Confirm scope','범위 확인'),
    'will_add': ('确认后将新增 {n} 条待审记录。', 'Pending records to add · {n}', '확인하면 대기 항목 {n}건이 추가됩니다.'),
    'preview_heading': ('确认前核对每一行','Review before applying','적용 전 각 행 확인'),
    'expires_in': ('尚未写入。预览 5 分钟内有效，可取消。','Nothing saved yet. The preview expires after 5 minutes.','아직 저장되지 않았습니다. 미리보기는 5분 후 만료됩니다.'),
    'received': ('输入行','Input rows','입력 행'),
    'would_add': ('预计新增','To add','추가 예정'),
    'added': ('已新增','Added','추가됨'),
    'duplicates': ('重复','Duplicates','중복'),
    'filtered': ('已过滤','Filtered','제외'),
    'preview_changes': ('新增受限编号 {n} 个，隐藏 {hide} 条记录，其中 {approved} 条已通过。',
                        'New holds {n} · Records to hide {hide} · Already approved {approved}',
                        '새 차단 {n}개 · 숨길 항목 {hide}건 · 이미 승인된 항목 {approved}건'),
    'hold_warning': ('该范围内的所有版本都会退出列表和后续导出，不能在此恢复。原文仍在数据库，旧备份和下载不受影响。',
                     'All matching revisions leave the queue and future exports. This cannot be undone here. SQLite retains the evidence. Old backups and downloads remain unchanged.',
                     '해당하는 모든 버전을 목록과 이후 내보내기에서 제외합니다. 여기서 복구할 수 없습니다. 원문은 DB에 남으며 기존 백업과 다운로드에는 영향이 없습니다.'),
    'hold_rows': ('核对受限编号','Check affected references','차단 번호 확인'),
    'row_effect': ('隐藏 {would_hide} · 已通过 {approved_to_hide}',
                   'Hide {would_hide} · Approved {approved_to_hide}',
                   '숨김 {would_hide} · 승인 {approved_to_hide}'),
    'confirm_holds': ('我已核对受限编号，确认应用这些限制。','I checked the references and accept these holds.','번호를 확인했으며 차단 적용에 동의합니다.'),
    'apply_intake': ('确认并写入','Confirm and save','확인 후 저장'),
    'cancel_intake': ('取消预览','Cancel preview','미리보기 취소'),
    'done_intake': ('本批已处理','Batch processed','묶음 처리 완료'),
    'result_changes': ('新增限制 {n} 个，已隐藏 {hide} 条，其中已通过 {approved} 条。',
                       'New holds {n} · Hidden {hide} · Previously approved {approved}',
                       '새 차단 {n}개 · 숨김 {hide}건 · 이전 승인 {approved}건'),
    'again': ('继续导入','Another batch','다른 묶음'),
    'recent': ('此来源的近期记录','Recent batches from this source','이 출처의 최근 기록'),
    'changes': ('新增 {added} · 重复 {duplicates} · 隐藏 {hidden}','Added {added} · Duplicates {duplicates} · Hidden {hidden}','신규 {added} · 중복 {duplicates} · 숨김 {hidden}'),
    'no_changes': ('尚无已确认批次','No confirmed batches yet','아직 확인된 묶음이 없습니다'),
    'check_input': ('未保存。请检查表头、许可、内容和格式。','Nothing saved. Check columns, permission, values and format.','저장하지 않았습니다. 열, 허가, 내용과 형식을 확인하세요.'),
    'old_source': ('同名来源有未关联记录，无法保证撤回范围。请先核对旧数据。',
                   'Untracked records use this source. Check legacy data before applying holds.',
                   '같은 출처에 연결되지 않은 기록이 있습니다. 차단 전에 기존 자료를 확인하세요.'),
    'bad_encoding': ('请将文件另存为 UTF-8。','Save the file as UTF-8.','UTF-8로 다시 저장하세요.'),
    'one_input': ('选择一个文件或粘贴表格，不能同时使用。','Choose one file or paste data, not both.','파일과 붙여넣기 중 하나만 사용하세요.'),
    'requires_hold': ('请核对并确认限制范围，再重新预览。','Check the scope of holds and preview again before confirming.','차단 범위를 확인하고 다시 미리보기하세요.'),
    'no_changes_saved': ('预览已取消。未修改数据库。','Preview cancelled. No records changed.','미리보기를 취소했습니다. 변경된 기록이 없습니다.'),
}


def _scope(t, session):
    return (f'<div class="scope"><div><small>{t["source_tag"]}</small><b>{h(session.source)}</b></div>'
            f'<div><small>{t["basis_label"]}</small><b>{h(session.basis)}</b></div></div>')


def _accounts(t,session,csrf,copy):
    if not session.lead_sheet or session.pending:
        return ''
    choices = ''.join(f'<option value="{h(name)}"></option>' for name in sorted(session.accounts))
    return f"""<details class="panel accounts"><summary>{t['switch']}</summary>
    <form action="./intake-source" method="post" autocomplete="off">{csrf}{hidden('copy','yes' if copy else 'no')}
    <p>{t['switch_help']}</p><label>{t['source']}<input required name="source" list="accounts"
      maxlength="30" pattern="[a-z][a-z0-9_\\-]*" placeholder="{h(session.source)}"></label>
    <datalist id="accounts">{choices}</datalist>
    <label>{t['basis_label']}<input name="basis" maxlength="240"></label>
    <button>{t['switch']}</button></form></details>"""


def _return_form(t,csrf):
    return f"""<details id="return" class="panel" open><summary>{t['return_calls']}</summary>
    <p>{t['return_help']}</p><form class="file-form" action="./intake-return" method="post"
    enctype="multipart/form-data" autocomplete="off">{csrf}{hidden('fmt','leads')}{hidden('offset','')}
    {hidden('mapping','')}{hidden('pasted','')}{t.get('_account','')}
    <label>{t['return_calls']}<input name="upload" required type="file" accept=".xlsx" multiple></label>
    <button>{t['sample_preview']} →</button></form></details>"""


def _returned(t,plan,csrf='',ticket=''):
    errors = dict(plan['issues'],missing=plan['missing'],skipped=plan.get('skipped',[]))
    def positions(values):
        return '、'.join(t['call_row'].format(n=n) for n in values)
    urgent = errors.pop('unresolved_refusal',[])
    body = (f'<div class="hold" role="alert"><strong>{t["unresolved_refusal"]}</strong>'
            f'<p>{positions(urgent)}</p></div>') if urgent else ''
    body += ''.join(f'<div class="hold">{t[k]} · <div class="warning-rows">{positions(v)}</div></div>'
                    for k,v in errors.items() if v)
    if not ticket:
        return '<h2>'+t['saved_calls'].format(**plan)+'</h2>'+body
    def value(item):
        return ' · '.join((t[item['status']],h(item['note']) or '—',h(item['next_contact']) or '—'))
    problems = {}
    for reason,field in [('invalid_date','next_contact'),('invalid_note','call_note'),('unknown_status','follow')]:
        for n in errors.get(reason,[]):
            problems.setdefault(n,[]).append(field)
    def line(row):
        details = [t['group_choice'].format(n=row['group']) if field=='follow' and row['group']
                   else t[field]+' · '+t['unchanged_cell'] for field in problems.get(row['row'],[])]
        warning = {'stop':t['call_stop'],'possible':t['call_possible'],'':''}[row['refusal']]
        choose = (f'<label class="permission"><input type="checkbox" name="ids" value="{row["row"]}">'
                  f'{t["conflict_choice"]}</label>' if row['conflict'] else '')
        return (f'<div class="call-entry"><b>{t["call_row"].format(n=row["row"])} · {t["id"]} {row["id"]}</b>'
                f'<strong class="caution">{warning}</strong>'
                f'<p>{value(row["before"])} → {value(row["after"])}</p>{" · ".join(details)}{choose}</div>')
    fields = csrf+hidden('ticket',ticket)
    def chunks(items,render):
        for start in range(0,len(items),50):
            chunk = items[start:start+50]
            inner = ''.join(map(render,chunk))
            if len(items)>50:
                summary = t['remaining_rows'].format(a=start+1,b=start+len(chunk))
                inner = f'<details><summary>{summary}</summary>{inner}</details>'
            yield inner
    options = ''.join(f'<option value="{k}">{t[k]}</option>' for k in core.FOLLOW)
    def pick(group):
        label = t['group_rows'].format(n=len(group['rows']))
        return (f'<label>{group["group"]}. {h(group["value"])} · {label}<small>{positions(group["rows"])}</small>'
                f'<select name="group{group["group"]}"><option value="">{t["keep_group"]}</option>'
                f'{options}</select></label>')
    groups = ''.join(chunks(plan['unknown_groups'],pick))
    if groups:
        groups = f'<section class="group-picks"><h3>{t["choose_group"]}</h3>{groups}</section>'
    ordered = sorted(plan['rows'],key=lambda r:not (r['conflict'] or r['refusal']))
    lines = ''.join(chunks(ordered,line))
    save = f'<button>{t["apply_intake"]}</button>' if lines else ''
    return f"""<section class="panel returned"><h2>{t['changes_count'].format(n=plan['changes'])}</h2>{body}
    <form action="./intake-apply" method="post">{fields}{groups}<div class="outcomes" tabindex="0">{lines}</div>{save}</form>
    <form action="./intake-cancel" method="post">{fields}<button class="btn">{t['cancel_intake']}</button></form></section>"""


def _instructions(t, session):
    columns = ('ticket_ref, permission, revision, turn, role, message' if session.kind=='support'
               else 'submission_ref, permission, service_request')
    rows = ''.join(f'<li><code>{state}</code><span>{t[state]}</span></li>'
                   for state in ('allowed','unknown','declined','withdrawn'))
    return f"""<section class="panel manual"><h3>{t['instructions']}</h3>
    <p>{t['required_fields']}</p><code>{columns}</code>
    <ul>{rows}</ul><p>{t['hold_help']}</p></section>"""


def _history(t, session):
    recent = intake.log(session.db,session.task,source=session.source,kind=session.kind)[:5]
    data = ''.join(f'<li><time>{h(entry["at"][:19])} UTC</time>'
                   f'<span>{h(t["changes"].format(**entry))}</span></li>' for entry in recent)
    return (f'<section class="panel recent"><h3>{t["recent"]}</h3>'
            + (f'<ul>{data}</ul>' if data else f'<p>{t["no_changes"]}</p>') + '</section>')


def _output_path(task):
    home = portable.download_home()
    if home is None:
        return ''  # Require an explicit destination in a stripped host environment.
    folder = home/'Downloads'
    if not folder.is_dir():
        folder = home
    base = f'RUNE-{task}-{datetime.now():%Y%m%d}'
    path = folder/(base+'.xlsx')
    index = 1
    while path.exists() or path.is_symlink():
        index += 1
        path = folder/f'{base}-{index}.xlsx'
    return '~/'+path.relative_to(home).as_posix()


def _output(t,task):
    return f"""{t.get('_before_copy','')}<p>{t['sensitive_copy']}</p><label>{t['output_required']}
        <input name="output" value="{h(_output_path(task))}" spellcheck="false"></label>
        <label>{t['status']}<select name="allrows"><option value="no">{t['approved']}</option>
        <option value="waiting">{t['waiting_only']}</option><option value="yes">{t['allrows']}</option></select></label>
        {t.get('_verified','')}
        <button type="submit" formaction="./intake-writeback">{t['call_sheet']}</button>"""


def _sheet_form(t,csrf,controls='',*,task=None,mode='own_ad',offset=None,copy=False):
    if offset is None:
        zone = datetime.now().astimezone().strftime('%z')
        offset = zone[:3]+':'+zone[3:]
    example = '' if controls else h('{"source_id":"Lead ID","text":"Message"}')
    upload = f"""<label>{t['original_file' if copy else 'local_file']}<input name="upload" type="file" accept=".xlsx,.csv,.tsv" multiple></label>
    <small>UTF-8 · GB18030 · UTF-16 BOM · 12 MiB · ≤ 5000</small>"""
    mapping = f"""<details><summary>{t['advanced_mapping']}</summary>
    <textarea name="mapping" aria-label="{t['mapping']}" rows="2" spellcheck="false" maxlength="1024"
        placeholder="{example}"></textarea></details>"""
    fields = csrf+hidden('fmt','leads')+controls+t.get('_account','')
    if copy:
        return f"""<section class="sheet"><h2>{t['call_sheet']}</h2>
        <form class="file-form" action="./intake-writeback" method="post" enctype="multipart/form-data"
            autocomplete="off">{fields}{hidden('pasted','')}{hidden('offset','')}
        {upload}{mapping}{_output(t,task)}</form></section>"""
    output = ''
    if task:
        output = f'<details><summary>{t["writeback"]}</summary>{_output(t,task)}</details>'
    return f"""<details class="sheet" open><summary>{t['leads']} · XLSX / CSV / TSV</summary>
    <p>{t['lead_help']}</p>
    <form class="file-form" action="./intake-preview" method="post" enctype="multipart/form-data"
          autocomplete="off">{fields}
    <label>{t['leads']}<select name="mode"><option value="own_ad">{t['own_ad']}</option><option value="keywords"{" selected" if mode=="keywords" else ""}>{t['keywords']}</option></select></label>
    {upload}
    <label>{t['paste']}<textarea name="pasted" rows="2" spellcheck="false"></textarea></label>
    <label>{t['offset']}<input name="offset" value="{h(offset)}" placeholder="+09:00" maxlength="6"></label>
    <small>{t["offset_help"]}</small>{mapping}
    <button type="submit">{t['sample_preview']} →</button>{output}</form></details>"""


def _start(t, session, csrf):
    if session.synthetic:
        cards = ''
        samples = (('cases','case-updates','case-withdrawals') if session.kind=='support'
                   else ('inquiries','withdrawals'))
        for i,key in enumerate(samples,1):
            description = t[('sample_one','sample_two','sample_three')[i-1]]
            cards += f"""<form class="fixture" method="post" action="./intake-preview">
              {csrf}{hidden('sample',key)}
              <div><small>0{i}　/　{key}.csv</small><h3>{t[key]}</h3>
              <p>{description}</p></div>
              <button class="{'accent' if i==1 else 'btn'}" type="submit" data-sample="{key}">{t['sample_preview']} →</button>
            </form>"""
        content = f'<h2>{t["demo_heading"]}</h2><p>{t["sample_intro"]}</p>{cards}'
    else:
        example = h('{"ticket_ref":"ref","permission":"scope","revision":"version",'
                    '"turn":"index","role":"author","message":"question"}' if session.kind=='support'
                    else '{"source_id":"ref","permission":"scope","text":"question"}')
        content = f"""<h2>{t['choose']}</h2><p>{t['intro']}</p>
        <form class="file-form" action="./intake-preview" method="post" enctype="multipart/form-data"
              autocomplete="off">{csrf}
        <div class="file-row"><label>{t['local_file']}
        <input name="upload" type="file" accept=".csv,.tsv,.json"></label>
        <label>{t['format']}<select name="fmt"><option value="csv">CSV</option>
        <option value="tsv">TSV</option><option value="json">JSON</option></select></label></div>
        <small>{t['limits']}</small>
        <label>{t['paste']}<textarea name="pasted" dir="auto" spellcheck="false"
            placeholder="{h(t['paste_hint'])}" rows="5"></textarea></label>
        <details><summary>{t['mapping']}</summary>
        <textarea name="mapping" aria-label="{t['mapping']}" spellcheck="false" rows="2"
            maxlength="1024" placeholder="{example}"></textarea></details>
        <label class="permission"><input type="checkbox" name="allowed" value="yes" required>
        <span>{t['permission_check']}</span></label>
        <button type="submit">{t['sample_preview']} →</button></form>"""
        if session.kind=='form':
            lead = _sheet_form(t,csrf,task=session.task if session.can_return else None)
            return (f'<div class="intake-grid"><div class="panel">{lead}'
                    f'<details class="strict"><summary>{t["strict_form"]}</summary>'
                    f'<p>{t["use_lead_sheet"]}</p><section class="panel">{content}</section>{_instructions(t,session)}</details></div>'
                    f'<div>{_history(t,session)}</div></div>')
    return (f'<div class="intake-grid"><section class="panel">{content}</section>'
            f'<div>{_instructions(t,session)}{_history(t,session)}</div></div>')


def _metrics(t, data, preview):
    slots = ('received','would_add' if preview else 'added','duplicates','filtered')
    if data.get('sheet') or data.get('kind')=='leads':
        if data.get('would_update'):
            slots += ('would_update',)
        for key,label in [('updated','applied_updates'),('skipped_updates','omitted_updates')]:
            if data.get(key):
                slots += (label,)
                data = dict(data,**{label:data[key]})
    total = data['received']
    nums = [data[k] if k!='filtered' else sum(data[k].values()) for k in slots]
    cells = ''.join(f'<div><small>{t[k]}</small><b>{n}</b></div>' for k,n in zip(slots, nums)
                    if n or not data.get("sheet"))
    bar = ''.join(f'<i style="width:{100*n/total:.4f}%"></i>' for n in nums[1:])
    line = f'<small class="row-counts">{t["row_counts"].format(**data)}</small>' if 'input_rows' in data else ''
    if data.get('unmatched'):
        line += f'<small>{t["unmatched"]} · {data["unmatched"]}</small>'
    return f'<div class="metrics">{cells}</div><div class="proportions" aria-hidden="true">{bar}</div>{line}'


def _updates(t, plan, rows):
    if plan.get('would_update'):
        return f"""<label class="permission update"><input type="checkbox" name="confirm_updates" value="yes" checked>
            <span>{t['update_rows'].format(n=plan['would_update'])}</span></label>"""
    if not plan.get('would_replace'):
        return ''
    impact = ''
    for row in rows:
        if 'replace' not in row:
            continue
        previous = row['replace']
        label = f'v{previous["revision"]} → v{row["revision"]}'
        if previous['approved']:
            label += ' · '+t['approved']
        impact += f'<li><bdi>#{row["row"]} · {h(row["ref"])}</bdi> <span>{h(label)}</span></li>'
    return f"""<div class="hold update"><b>{t["review_updates"].format(**plan)}</b>
    <ul class="impact" tabindex="0">{impact}</ul><p>{t['update_warning']}</p>
    <label class="permission"><input type="checkbox" name="confirm_updates" value="yes" required>
    <span>{t['confirm_updates']}</span></label></div>"""


def _ticket_label(t, row):
    if 'revision' not in row:
        return ''
    turns = ', '.join(map(str,row['customer_turns']))
    label = h(t['turn_list'].format(turns=turns))
    return f'<small class="turns">v{row["revision"]} · {label}</small>'


def _skipped(t,plan):
    if not plan.get('skipped_count'):
        return ''
    rows = ''.join(f'<li>#{r["sheet_row"]} · {t[r["reason"]]}</li>' for r in plan['skipped_rows'])
    return f'<b>{t["skipped_rows"].format(n=plan["skipped_count"])}</b><ul>{rows}</ul>'


def _line(label,values):
    if not values:
        return ''
    return f'<p><b>{h(label)}</b> · {h(", ".join(map(str,values)))}</p>'


def _positions(t,numbers):
    return [t['sheet_positions'].format(positions=', '.join(map(str,numbers)))] if numbers else []


def _recognition(t,plan):
    if plan.get('possible_contact_rows'):
        return _line(t['warn_contacts'],plan['possible_contact_rows'])
    sheet = plan.get('sheet')
    if not sheet:
        return ''
    def positions(numbers):
        return _positions(t,[n+sheet['header_row'] for n in numbers])
    info = _line(t['leads'],[t[sheet['mode']]])
    permission = t['batch_needed' if sheet.get('statement') else 'per_row']
    info += f'<p>{permission} {t["check_contacts"]}</p>'+_skipped(t,plan)
    if sheet.get('hidden_rows'):
        info += _line(t['hidden_rows'],[sheet['hidden_rows']])
    if sheet['offset']:
        info += _line(t['offset'],['UTC'+sheet['offset']])
    if plan.get('ignored_blanks'):
        info += _line(t['ignored_blanks'],[plan['ignored_blanks']])
    info += _line(t['contact_change'],_positions(t,plan.get('contact_changed_rows',[])))
    info += _line(t['bind_original_rows'],positions(plan.get('bind_original_rows',[])))
    info += _line(t['boolean_columns'],sheet.get('boolean_columns'))
    info += _line(t['cleaned'].format(n=plan['redacted']),positions(sheet['redacted_rows']))
    info += _line(t['omitted_times'],positions(sheet['omitted_times']))
    info += _line(t['skipped_times'],positions(sheet['missing_timezone']))
    missing = positions(sheet['missing_text_rows'])
    info += _line(t['missing_text_rows'].format(n=len(sheet['missing_text_rows'])),missing)
    return f'<section class="recognition">{info}</section>'


def _columns(t,sheet):
    fmt = sheet['format'].upper()
    info = _line(t['format'],[fmt,sheet['worksheet']] if fmt=='XLSX' else [fmt,sheet['encoding']])
    if sheet['blank_rows']:
        info += _line(t['blank_rows'],[sheet['blank_rows']])
    info += _line(t['column_matches'],[f'{t["lead_"+k]} ← {v}' for k,v in sheet['mapping'].items()])
    for key in ('identity','not_permission','empty_columns','dropped'):
        info += _line(t[key],sheet.get(key))
    return f'<section class="recognition">{info}</section>'


def _warning(t,ui,session,positions=(),*,copy=False,before=False):
    n = len(positions)
    if not (n or before):
        return ''
    if before:
        n = sum(core.search(session.db,session.task,status=status,possible_refusal='yes',limit=1)['total']
                for status in ('','unmatched'))
    key = 'possible_before' if before else 'possible_skipped' if copy else 'possible_total'
    message = t[key].format(n=n)
    links = ''
    if n:
        links = f'<a class="btn" href="{href({},ui=ui,possible_refusal="yes")}">{t["possible_list"]} →</a>'
        if core.search(session.db,session.task,status='unmatched',possible_refusal='yes',limit=1)['total']:
            links += f'<a class="btn" href="{href({},ui=ui,status="unmatched",possible_refusal="yes")}">{t["unmatched"]} →</a>'
    if not n:
        return f'<p>{message}</p>'
    rows = f'<p class="warning-rows" tabindex="0">{_positions(t,positions)[0]}</p>' if positions else ''
    return f'<div class="hold" role="alert"><strong>{message}</strong>{rows}{links}</div>'


def _preview(t, session, csrf, ui):
    current = session.pending
    plan = current['plan']
    if current.get('returning'):
        return _returned(t,plan,csrf,current['ticket'])
    ticket = hidden('ticket',current['ticket'])
    rows = []
    def priority(r):
        if r.get('staff_refusal') or r.get('new_hold') or r.get('possible_refusal'):
            return 0
        return 1 if any(k in r for k in ('changes','contact_changed','customer_count','refusal_row',
                                        'refusal_lead','refusal_source','possible_customer','legacy_ids')) else 2
    ordered = current['rows']
    missing = set(plan.get('sheet',{}).get('missing_text_rows',[]))
    if plan.get('sheet'):
        ordered = sorted(ordered,key=priority)
    for row in ordered:
        if 'first_sheet_row' in row:
            row = dict(row,first_row=row['first_sheet_row'])
        key = row.get('reason',row['outcome'])
        text = t[key] if key in ('declined','withdrawn','unknown','withheld') else t['plan_'+key].format(**row)
        if row.get('status')=='unmatched':
            text += ' · '+t['unmatched']
        if row.get('exclude'):
            text += ' · '+t['exclude']+' '+', '.join(row['exclude'])
        if row.get('staff_note'):
            text += ' · '+t['staff_note']
        if row['row'] in missing:
            text += ' · '+t['no_message']
        extra = customer(t,row,ui)
        if row.get('lead_id'):
            target = href({},ui=ui,id=row['lead_id'])
            extra = f'<a href="{target}">#{row["lead_id"]}</a> '+extra
        if row.get('staff_refusal') and key!='withheld':
            state = row.get('previous_status')
            effect = (t['note_stays'] if state=='rejected' else
                      t['note_change'].format(state=t[state]) if state else t['note_exclude'])
            text = t['note_hit'].format(field=t['lead_'+row['refusal_field']],hit=row['staff_refusal'],effect=effect)
            key = 'staff_refusal'
        elif row.get('refusal_row'):
            text += ' · '+t['refusal_row'].format(n=row['refusal_row'])
        if row.get('contact_changed'):
            text += ' · '+t['contact_change']
        for field,change in row.get('changes',{}).items():
            extra += f'<small>{t["lead_"+field]} · {h(change["before"])} → {h(change["after"])}</small>'
        for pos in row.get('related_rows',[]):
            extra += f'<a href="#sheet-{pos}">#{pos}</a> '
        if row.get('legacy_ids'):
            text += ' · '+t['legacy_ids']+' '+', '.join(map(str,row['legacy_ids']))
        ref = row['ref']
        number = row.get("sheet_row",row["row"])
        caption = f'{number} · {h(ref)}'
        if plan.get('sheet') and len(ref)>=20:
            caption = f'{number}<br><bdi title="{h(ref)}">{h(ref[:7])}…{h(ref[-4:])}</bdi>'
        marker = ' data-possible' if row.get('possible_refusal') else ''
        rows.append(f'<li data-outcome="{row["outcome"]}" data-reason="{key}"{marker}>'
                    f'<b id="sheet-{row.get("sheet_row",row["row"])}">{caption}{_ticket_label(t,row)}</b><span dir="auto">{h(row["excerpt"]) or "—"}{extra}</span>'
                    f'<em>{h(text)}</em></li>')
    if plan.get('sheet') and len(rows)>100:
        rows = rows[:100]+['<li class="more-rows"><details><summary>'+
            t['remaining_rows'].format(a=start+1,b=min(start+100,len(rows)))+
            '</summary><ol>'+''.join(rows[start:start+100])+'</ol></details></li>'
            for start in range(100,len(rows),100)]
    remap = ''
    if plan.get('sheet'):
        sheet = plan['sheet']
        mapping = sheet['mapping']
        headers = list(mapping.values())+sheet['dropped']
        controls = hidden('sheet',sheet.get('worksheet',''))
        for name,field in MAP_FIELDS.items():
            options = []
            for column in headers:
                if leads.private(column) and column!=mapping.get('permission'):
                    continue
                selected = ' selected' if column==mapping.get(field) else ''
                options.append(f'<option value="{h(column)}"{selected}>{h(column)}</option>')
            controls += (f'<label>{t["lead_"+field]}<select name="{name}">'
                         f'<option value="">—</option>{"".join(options)}</select></label>')
        remap = (_columns(t,sheet)+'<details><summary>'+t['remap']+'</summary>'+
                 _sheet_form(t,csrf,controls,mode=sheet['mode'],offset=sheet['offset'] or '',task=session.task if session.can_return else None)+'</details>')
    consent = ''
    if plan.get('sheet',{}).get('statement'):
        consent = f"""<label class="permission hold"><input type="checkbox" name="confirm_batch" value="yes" required>
        <span>{t['batch_check']}</span></label>"""
    hold = ''
    if plan['new_holds']:
        warning = t['preview_changes'].format(n=plan['new_holds'],hide=plan['would_hide'],
                                              approved=plan['approved_to_hide'])
        changes = ''.join(
            f'<li><bdi>#{r.get("sheet_row",r["row"])} · {h(r["ref"])}</bdi> <span>{t["row_effect"].format(**r["new_hold"])}</span></li>'
            for r in current['rows'] if 'new_hold' in r)
        impact = f'<ul class="impact" tabindex="0">{changes}</ul>'
        if plan['new_holds'] > 2:
            impact = f'<details><summary>{t["hold_rows"]}</summary>{impact}</details>'
        hold = f"""<div class="hold"><b>{warning}</b>{impact}<p>{t['hold_warning']}</p>
        <label class="permission"><input type="checkbox" name="confirm_holds" value="yes" required>
        <span>{t['confirm_holds']}</span></label></div>"""
    if plan.get('note_excluded'):
        hold += '<div class="hold"><b>'+t['note_impact'].format(**plan)+'</b></div>'
    warning = ''
    if plan.get('possible_refusals'):
        warning = (f'<div class="hold"><b>{t["possible_total"].format(n=plan["possible_refusals"])}</b>'
                   f'<label><input type="checkbox" id="only-possible"> {t["possible_only"]}</label></div>')
    if plan.get('other_source'):
        warning += '<p class="hold">'+t['other_source']+' · '+h(plan['other_source'])+'</p>'
    conclusion = '' if plan.get('sheet') and (not plan['would_add'] or plan.get('note_excluded')) else (
        '<p>'+t['will_add'].format(n=plan['would_add'])+'</p>')
    return f"""<section class="panel"><h2>{t['preview_heading']}</h2>{warning}<p>{t['expires_in']}</p>
    {_metrics(t,plan,True)}{_recognition(t,plan)}
    <div class="preview-grid">
    <ol class="results" aria-label="{t['show_plan']}" tabindex="0">{''.join(rows)}</ol>
    <section class="confirm-panel"><h3>{t['review_changes']}</h3>
    {conclusion}
    <form action="./intake-apply" method="post" id="commit">{csrf}{ticket}{consent}{hold}
    {_updates(t,plan,current['rows'])}</form>
    <div class="confirm-row"><form action="./intake-cancel" method="post">{csrf}{ticket}
    <button type="submit" class="btn">{t['cancel_intake']}</button></form>
    <button type="submit" form="commit" class="accent">{t['apply_intake']} →</button></div>
    </section></div>{remap}</section>"""


def _summary(t, result, queue, back, session, ui):
    if result.get('returned'):
        return _returned(t,result)+f'<a class="btn" href="{back}">{t["again"]}</a>'+queue
    copy = 'written' in result
    positions = result['rows'].get('possible_refusal',[]) if copy else result.get('possible_refusal_rows',[])
    warning = _warning(t,ui,session,positions,copy=copy)
    if 'written' in result:
        title = t['written'].format(n=result['written']) if result['written'] else t['no_copy']
        rows = ''.join(f'<p>{t["not_found_row" if k=="unmatched" else k]} ({len(v)}) · {_positions(t,v)[0]}</p>'
                       for k,v in result['rows'].items() if k!='possible_refusal')
        if result.get('output'):
            rows = f'<pre>{h(result["output"])}</pre>'+rows
        if result['rows'].get('unmatched'):
            rows += '<p>'+t['not_imported'].format(n=len(result['rows']['unmatched']))+'</p>'
        if result.get('missing_count'):
            rows += (f'<p>{t["missing_approved"]} ({result["missing_count"]}) · '
                     f'{h(", ".join(result["missing_approved"]))}</p>')
        return (f'<section class="panel">{warning}<h2>{title}</h2><p>{t["sensitive_copy"]}</p>{rows}'
                f'<div class="confirm-row"><a class="btn" href="{back}">{t["again"]}</a>{queue}</div></section>')
    message = t['result_changes'].format(n=result['new_holds'],hide=result['hidden'],approved=result['approved_hidden'])
    for key,label in [('updated','updated_total'),('skipped_updates','skipped_updates')]:
        if key in result:
            message += ' · '+t[label].format(n=result[key])
    if result.get('note_excluded'):
        message += ' · '+t['note_impact'].format(**result)
    if 'replaced' in result:
        message += ' · '+t['result_updates'].format(**result)
    return f"""<section class="panel" data-added="{result['added']}" data-hidden="{result['hidden']}"
    data-replaced="{result.get('replaced',0)}">
    <h2>{t['done_intake']}</h2>{warning}<p>{message}</p>{_metrics(t,result,False)}{_skipped(t,result)}
    <div class="confirm-row"><a class="btn" href="{back}">{t['again']}</a>{queue}</div></section>"""


def _pick_headers(t,details,csrf,back,task,copy):
    possible = details['permission_candidates']
    fields = details['fields']
    available = [name for name in details['headers']
                 if name not in possible and not leads.private(name)]
    choices = ''.join(f'<option value="{h(n)}">{h(n)}</option>' for n in available)
    controls = ''
    for name,field in MAP_FIELDS.items():
        if field in fields and field!='permission':
            controls += (f'<label>{t["lead_"+field]}<select name="{name}" required>'
                         f'<option value="">{t["pick_column"]}</option>{choices}</select></label>')
    if 'permission' in fields:
        known = [n for n in possible if leads.key(n) in leads.KEYS['permission']]
        for i,header in enumerate(possible):
            title = h(header)
            if known==[header]:
                controls += f'<p>{t["per_row"]} · {title}</p>'
                continue
            use = ''
            if leads.permission_candidate(header) or not leads.private(header):
                use = f'<option value="use:{title}">{t["use_permission"]}</option>'
            controls += (f'<label>{t["lead_permission"]} · <bdi>{title}</bdi><select name="decision{i}" required>'
                         f'<option value="">{t["pick_permission"]}</option>'
                         f'{use}'
                         f'<option value="ignore:{title}">{t["ignore_permission"]}</option></select></label>')
    heading = t['no_headers'] if details['no_matches'] else t['choose_columns']
    labels = ' · '.join(t['lead_'+field] for field in fields)
    return (f'<section class="panel" role="alert"><h2>{heading}</h2><b>{labels}</b>'
            f'<p>{t["pick_again"]}</p>{_sheet_form(t,csrf,controls,task=task,copy=copy)}'
            f'<a class="btn" href="{back}">← {t["again"]}</a></section>')


def _error(t, error, back, csrf, task=None, copy=False):
    code = str(error)
    rows = error.details.get('rows',()) if isinstance(error,core.Problem) else ()
    issues = ''.join(f'<p>#{r.get("sheet_row",r["row"])} · {h(r["field"])} · {h(r["reason"])} · {h(r["expected"])}</p>'
                     for r in rows if 'sheet_row' not in r)
    issues += ''.join(f'<p>#{r["sheet_row"]} · {h(t.get(r["reason"],r["reason"]))}</p>'
                      for r in rows if 'sheet_row' in r)
    key = {'source_conflict':'old_source','plan_changed':'stale_plan','confirm_holds_required':'requires_hold',
           'confirm_updates_required':'requires_update','revision_conflict':'version_issue',
           'invalid_encoding':'bad_encoding','choose_one_input':'one_input'}.get(code, 'check_input')
    details = error.details if isinstance(error,core.Problem) else {}
    reason = code.split(':')[-1]
    if code=='other_source':
        return f'<p class="hold" role="alert">{t["other_source"]} · {h(details["source"])}</p>'+_sheet_form(t,csrf,task=task,copy=True)
    if code=='choose_sheet':
        options = ''.join(f'<option value="{h(v)}">{h(v)}</option>' for v in details['sheets'])
        pick = f'<label>{t["choose_sheet"]}<select name="sheet" required><option value="">—</option>{options}</select></label>'
        return _sheet_form(t,csrf,pick,task=task,copy=copy)
    if code=='reverse_permission':
        names = h(', '.join(details['columns']))
        return (f'<section class="panel" role="alert"><h2>{names}</h2><p>{t["reverse_permission"]}</p>'
                f'<a class="btn" href="{back}">← {t["again"]}</a></section>')
    if code in ('choose_headers','permission_column') and details.get('headers'):
        return _pick_headers(t,details,csrf,back,task,copy)
    if details.get('headers'):
        key = 'private_column' if reason=='private_column' else 'bad_headers'
        issues += '<p>'+h(', '.join(details['headers']))+'</p><p>'+h(', '.join(details['fields']))+'</p>'
    elif reason in ('invalid_mapping','invalid_json','duplicate_key'):
        key = 'bad_mapping'
    elif reason in ('invalid_reference','invalid_time','missing_text','invalid_sheet_header',
                    'invalid_offset','scientific_reference','phone_reference','save_csv_utf8','invalid_csv','invalid_permission','split_sheet','unnamed_column'):
        key = reason
    elif reason=='mixed_copies' or reason in ad_labels.TEXT:
        key = reason
    elif reason=='confirm_batch_required':
        key = 'batch_needed'
    if key=='split_sheet' and details.get('limit')==5000:
        key = 'split_ads'
    message = t[key].format(**details) if key in ('split_sheet','split_ads','unnamed_column') else t[key]
    if key=='invalid_csv' and 'line' in details:
        message += ' (line '+str(int(details['line']))+')'
    public = code if re.fullmatch(r'(?:row_\d+:)?[a-z_0-9]{1,48}',code) else 'invalid_form'
    if any('sheet_row' in r for r in rows):
        public = reason
    if 'sheet_row' in details:
        message += ' #'+str(details['sheet_row'])
    return (f'<section class="panel" role="alert"><h2>{message}</h2><p><code>{h(public)}</code></p>{issues}'
            f'<a class="btn" href="{back}">← {t["again"]}</a></section>')


def render(session, ui, token, *, result=None, error=None, cancelled=False, copy=False):
    with core.read_snapshot(session.db):
        return _render(session,ui,token,result,error,cancelled,copy)


def _render(session, ui, token, result, error, cancelled, copy):
    t = labels(ui)
    index = tuple(LANGUAGES).index(ui)
    t.update({k:v[index] for k,v in TEXT.items()})
    if session.kind=='support':
        t.update({k:v[index] for k,v in support_labels.TEXT.items()})
        t['intake'] = t['support']
    csrf = hidden('csrf',token)+hidden('ui',ui)
    if session.lead_sheet:
        t['_verified'] = f'<label class="permission"><input type="checkbox" name="verified" value="yes">{t["verified"]}</label>'
        t['_account'] = hidden('account',session.source)+hidden('scopekey',session.scopekey)
    task = core.details(session.db,session.task)
    unmatched = task['counts'].get('unmatched',0)
    queue = (f'<a class="btn accent" data-queue href="{href({},ui=ui)}">'
             f'{t["queue"].format(n=task["total"]-unmatched)} →</a>')
    if unmatched:
        queue += (f'<a class="btn" href="{href({},ui=ui,status="unmatched")}">'
                  f'{t["unmatched"]} · {unmatched} →</a>')
    back = href({},path='./intake',ui=ui)
    panel = {'panel':'writeback'} if copy else {}
    langs = '<nav class="langs">'+''.join(
        f'<a lang="{k}" aria-current="{"true" if k==ui else "false"}" '
        f'href="{href(panel,path="./intake",ui=k)}">{v}</a>' for k,v in LANGUAGES.items())+'</nav>'
    session.expire(check_changes=True)
    step = 3 if result else 2 if session.pending else 1
    steps = ''.join(f'<li aria-current="{"step" if idx==step else "false"}"><b>0{idx}</b>'
                    f'<span>{t["step"+str(idx)]}</span></li>' for idx in (1,2,3))
    if copy or (session.can_return and session.kind=='form' and not result):
        t['_before_copy'] = _warning(t,ui,session,before=True)
    if error:
        content = _error(t,error,back,csrf,session.task if session.can_return else None,copy)
    elif copy:
        steps = ''
        content = _sheet_form(t,csrf,task=session.task,copy=True)
    elif result:
        content = _summary(t,result,queue,back,session,ui)
    elif session.pending:
        content = _preview(t,session,csrf,ui)
    else:
        content = (f'<p role="status">{t["no_changes_saved"]}</p>' if cancelled else '') + _start(t,session,csrf)
    if session.can_return and session.kind=='form' and not result and not error and (copy or not session.pending):
        content += _return_form(t,csrf)
    mode = t['synthetic'] if session.synthetic else t['local']
    if session.lead_sheet:
        attrs = (f'data-files data-back="{t["again"]}" data-done="{t["done_intake"]}" '
                 f'data-failed="{t["failed"]}" data-skip="{t["cancel_intake"]}"')
        content = content.replace('<form class="file-form"',f'<form {attrs} class="file-form"')
        content = content.replace(' multiple></label>',f' multiple></label><small>{t["multi_help"]}</small>')
    else:
        content = content.replace(' multiple></label>','></label>')
    return page(ui,t['intake'],f"""<main class="intake" data-step="{step}">
      <header><div class="title">{MARK}<h1>RUNE <span>{t['intake']}</span></h1>
        <span class="project">{h(task['task'])}</span><span class="profile">{h(task['config']['business'])}</span>
      </div><div class="right"><span class="mode">{mode}</span>{langs}</div></header>
      <div class="intake-nav"><ol class="steps">{steps}</ol>{queue if not result else ''}</div>
      {_scope(t,session)}{_accounts(t,session,csrf,copy)}{content}<footer>{t['notice']}</footer></main>""")
