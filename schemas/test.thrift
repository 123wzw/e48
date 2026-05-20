namespace * test

enum PhoneType {
    MOBILE = 0,
    HOME = 1,
    WORK = 2
}

struct PhoneNumber {
    1: string number,
    2: PhoneType type
}

struct Person {
    1: i32 id,
    2: string name,
    3: string email,
    4: list<PhoneNumber> phones
}

struct AddressBook {
    1: list<Person> people
}

service AddressBookService {
    void addPerson(1: Person person),
    Person getPerson(1: i32 id)
}
