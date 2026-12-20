"""Original Book storage fixture; only the disposable UI driver's child process."""
import json
import os
from deeptutor.book.models import Book, BookStatus, Page, PageStatus, Block, BlockType, BlockStatus, BookProposal, Spine, Chapter
from deeptutor.book.storage import get_book_storage

assert os.environ.get('CAMUS_SAVED_BOOK_FIXTURE') == 'isolated-native-ui'
book = Book(id='bk_11111111111111111111111111111111', title='A saved study book with a long title for responsive navigation', status=BookStatus.READY, proposal=BookProposal(title='A saved study book',estimated_chapters=3), page_count=3, chapter_count=3)
storage = get_book_storage()
assert storage.load_book(book.id) is None
storage.save_book(book)
chapters=[]
for number, title in enumerate(['Previous chapter', 'Current chapter', 'Next chapter'], 1):
    page = Page(id='pg_'+str(number)*32, book_id=book.id, title=title, status=PageStatus.READY, order=number)
    chapter=Chapter(title=title,order=number,page_ids=[page.id]);page.chapter_id=chapter.id;chapters.append(chapter)
    for section in range(1, 4):
        paragraph = '\n\n'.join('Reading section '+str(section)+', paragraph '+str(row)+'. '+('Compare an explanation with its evidence and write down a question. '*12) for row in range(1, 8))
        if os.environ.get("CAMUS_SECTION_SAMPLE") == "1":
            paragraph += f"\n\nLenswork in {book.title} chapter {number}."
            if section==3 and number==1 and book.title=="Optical instruments":
                paragraph += "\n\nStudents retained more facts after retrieval practice [7]."
                paragraph += "\n\n[7] Only experienced readers participated. Beginners were excluded."
            if section==3 and number==3 and book.title=="Modern observatories":
                paragraph += "\n\nActive recall helped pupils remember the material."
        page.blocks.append(Block(type=BlockType.TEXT, status=BlockStatus.READY, title='Section '+str(section), payload={'body':paragraph}))
    storage.save_page(page)
storage.save_spine(Spine(book_id=book.id,chapters=chapters))
print(json.dumps({'bookId':book.id,'pages':[p.id for p in storage.list_pages(book.id)],'nativeStorage':True,'modelCalls':False}))
