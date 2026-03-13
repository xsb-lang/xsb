:- export mcall/2 .

:- import psc_mod/2, stat_flag/2, stat_set_flag/2, slash/1, term_psc/2 from machine.
:- import call_cleanup/2, file_exists/1, open/1, open/3 from standard .
:- import '='/2, ':'/2,'=='/2,'\\=='/2,'\\=/2' from standard .
:- import current_module/1 from curr_sym .
:- import conset/2, conget/2, gennum/1, prepare/1 from gensym.
import load_dyn/3 from consult.

:- import clause/2, (dynamic)/1 from assert.



