from __future__ import annotations
from dataclasses import dataclass
from abc import ABC, abstractmethod

type BindID = int


class Term(ABC):
    @abstractmethod
    def reduce_once(self) -> Term:
        pass

    @abstractmethod
    def replace(self, name: str, id: BindID, term: Term) -> Term:
        pass


@dataclass(frozen=True)
class Variable(Term):
    name: str
    bind_id: BindID | None

    def __str__(self):
        if self.bind_id is None:
            return self.name
        else:
            return self.name + "'" + str(self.bind_id)

    def reduce_once(self) -> Term:
        return self

    def replace(self, name: str, id: BindID, term: Term) -> Term:
        if name == self.name and id == self.bind_id:
            return term
        else:
            return self


@dataclass(frozen=True)
class Abstraction(Term):
    arg: str
    id: BindID
    term: Term

    def __set_term(self, new_term: Term) -> Abstraction:
        if new_term is self.term:
            return self
        return Abstraction(self.arg, self.id, new_term)

    def __str__(self):
        return f"(\\{self.arg}'{self.id}.{self.term})"

    def reduce_once(self) -> Term:
        return self.__set_term(self.term.reduce_once())

    def replace(self, name: str, id: BindID, term: Term) -> Term:
        return self.__set_term(self.term.replace(name, id, term))


@dataclass(frozen=True)
class Application(Term):
    lhs: Term
    rhs: Term

    def __replace_lhs(self, new_lhs) -> Application:
        if new_lhs is self.lhs:
            return self
        return Application(new_lhs, self.rhs)

    def __replace_rhs(self, new_rhs) -> Application:
        if new_rhs is self.rhs:
            return self
        return Application(self.lhs, new_rhs)

    def __str__(self):
        return f"({self.lhs} {self.rhs})"

    def reduce_once(self) -> Term:
        new_lhs = self.lhs.reduce_once()
        if new_lhs is not self.lhs:
            return self.__replace_lhs(new_lhs)

        new_rhs = self.rhs.reduce_once()
        if new_rhs is not self.rhs:
            return self.__replace_rhs(new_rhs)

        if isinstance(self.lhs, Abstraction):
            return self.lhs.term.replace(self.lhs.arg, self.lhs.id, self.rhs)
        else:
            return self

    def replace(self, name: str, id: BindID, term: Term) -> Term:
        return self.__replace_lhs(self.lhs.replace(name, id, term)) \
                   .__replace_rhs(self.rhs.replace(name, id, term))


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, src: str):
        self.src = src
        self.__ch_idx = -1
        self.__bind_id: BindID = -1
        self.__binds: dict[str, BindID] = {}

    def __next_ch(self) -> str:
        self.__ch_idx += 1
        if self.__ch_idx >= len(self.src):
            return ''
        return self.src[self.__ch_idx]

    def __next_tok(self) -> str:
        while True:
            token = self.__next_ch()
            if token in '\\.()':
                return token
            elif token.isalnum():
                while ch := self.__next_ch():
                    if ch.isalnum():
                        token += ch
                    else:
                        break
                self.__ch_idx -= 1
                return token
            elif token.isspace():
                continue

    def __peek_tok(self) -> str:
        i = self.__ch_idx
        tok = self.__next_tok()
        self.__ch_idx = i
        return tok

    def __enter_bind(self, name) -> tuple[str, BindID | None]:
        save = name, self.__binds.get(name)
        self.__bind_id += 1
        self.__binds[name] = self.__bind_id
        return save

    def __exit_bind(self, save: tuple[str, BindID | None]):
        if save[1] is None:
            del self.__binds[save[0]]
        else:
            self.__binds[save[0]] = save[1]

    def __parse(self) -> Term:
        term: Term | None = None
        while tok := self.__peek_tok():
            if tok == '\\':
                new_term = self.__parse_abstraction()
            elif tok == '(':
                self.__next_tok()
                new_term = self.__parse()
                if self.__next_tok() != ')':
                    raise ParseError("unmatched (")
            elif tok.isalnum():
                if tok in self.__binds:
                    new_term = Variable(tok, self.__binds[tok])
                else:
                    new_term = Variable(tok, None)
                self.__next_tok()
            elif tok == ')':
                break
            else:
                raise ParseError(f"unexpected token '{tok}'")
            term = Application(term, new_term) if term is not None else new_term

        if term is None:
            raise ParseError("empty expression")
        return term

    def __parse_abstraction(self) -> Term:
        self.__next_tok()
        arg = self.__next_tok()
        save = self.__enter_bind(arg)
        id = self.__bind_id
        if not arg.isalnum():
            raise ParseError("expected variable")
        if self.__next_tok() != '.':
            raise ParseError("multiple arguments are not supported, expected '.'")
        term = self.__parse()

        abst = Abstraction(arg, id, term)

        self.__exit_bind(save)
        return abst

    def parse(self):
        term = self.__parse()
        if self.__peek_tok():
            raise ParseError("stray ')' in the file")
        return term


if __name__ == "__main__":
    code = r'(\n.\m.\f.\x.m f (n f x)) (\f.\x.f (f (f x))) (\f.\x.f (f x))'
    parser = Parser(code)
    try:
        expr = parser.parse()
    except ParseError as err:
        print(err)
        exit(1)
    while True:
        print(expr)
        if input().strip() == "!":
            break
        new_expr = expr.reduce_once()
        if new_expr is expr:
            break
        expr = new_expr
