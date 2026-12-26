"""Saved native rich content for the disposable learning UI profile only."""
import os
from deeptutor.book.models import Book, BookStatus, Page, PageStatus, Block, BlockType, BlockStatus, BookProposal, Spine, Chapter
from deeptutor.book.storage import get_book_storage
assert os.environ.get('CAMUS_SAVED_BOOK_FIXTURE') == 'isolated-native-ui'
s=get_book_storage();bid='bk_'+'8'*32;pid='pg_'+'8'*32
assert s.load_book(bid) is None
book=Book(id=bid,title='Reasoning and evidence',status=BookStatus.READY,proposal=BookProposal(title='Reasoning and evidence',estimated_chapters=1),page_count=1,chapter_count=1)
s.save_book(book);chapter=Chapter(title='Comparing claims',order=1,page_ids=[pid]);page=Page(id=pid,book_id=bid,title='Comparing claims',status=PageStatus.READY,order=1,chapter_id=chapter.id)
for kind,title,payload in [
(BlockType.TEXT,'A source and its claim',{'body':'Learner notes mention DeepTutor and OpenMAIC. Keep these literal source names unchanged.'}),
(BlockType.CALLOUT,'Check the evidence',{'variant':'key_idea','label':'Check the evidence','body':'A claim becomes useful when it can be checked against its source.'}),
(BlockType.CODE,'A small comparison',{'language':'python','code':'claim = 2 + 2\nprint(claim == 4)','explanation':'Compare a result with an explicit expectation.'}),
(BlockType.FLASH_CARDS,'Recall the distinction',{'cards':[{'front':'What supports a claim?','back':'Evidence from a source.','hint':'Think about what can be checked.'},{'front':'What identifies a source?','back':'Its citation.'}]}),
(BlockType.QUIZ,'Check your reasoning',{'questions':[{'question_id':'evidence-choice','question':'Which response checks a claim?','question_type':'choice','options':{'A':'Repeat it more confidently.','B':'Compare it with its source.'},'correct_answer':'B','explanation':'Checking the source connects a claim to evidence.'}]})]:page.blocks.append(Block(type=kind,title=title,status=BlockStatus.READY,payload=payload))
s.save_page(page);s.save_spine(Spine(book_id=bid,chapters=[chapter]))
