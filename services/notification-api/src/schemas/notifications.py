"""Схемы заявок на уведомления и ответов API."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    """Общая схема для входящих данных.

    Отклоняет поля, которых нет в описании заявки. Правило действует и для
    вложенных объектов, чтобы в очередь попадали только ожидаемые данные.
    """

    model_config = ConfigDict(extra="forbid")


RequestId = Annotated[
    UUID,
    Field(
        title="Идентификатор заявки",
        description="Отправитель создаёт новый UUID для каждой заявки. "
        "При повторе той же заявки сохраните исходный UUID.",
        examples=["1411728b-7169-4376-988d-c5f629174c12"],
    ),
]


class RegistrationData(StrictModel, title="Данные регистрации"):
    """Данные для приветствия нового пользователя.

    Воркер получает сведения о получателе из сервиса авторизации по его UUID.
    Передавать имя или адрес электронной почты не требуется.
    """

    user_id: UUID = Field(
        title="Получатель",
        description="UUID зарегистрированного пользователя в сервисе авторизации.",
        examples=["4b357c01-7c7c-4c61-a559-3f67c8215b73"],
    )


class FilmData(StrictModel, title="Данные фильма"):
    """Ссылка на фильм для события или рассылки.

    Воркер использует идентификатор для запроса названия фильма у сервиса контента.
    """

    film_id: UUID = Field(
        title="Фильм",
        description="UUID фильма в каталоге кинотеатра.",
        examples=["10da8c32-1a2c-4c50-a687-b2a69f2b7c82"],
    )


class EmptyData(StrictModel, title="Пустой объект"):
    """Рассылка без дополнительных данных.

    Передайте пустой объект `{}`, если для шаблона не нужен идентификатор фильма.
    """


class Registration(StrictModel, title="Регистрация пользователя"):
    """Событие регистрации пользователя.

    Воркер выберет шаблон и каналы для операции `user.registered`.
    Уведомление предназначено только зарегистрированному пользователю.
    """

    request_id: RequestId
    operation: Literal["user.registered"] = Field(
        title="Операция", description="Значение `user.registered` означает регистрацию."
    )
    data: RegistrationData = Field(
        title="Данные регистрации",
        description="Укажите нового пользователя в `user_id`.",
    )


class FilmCreated(StrictModel, title="Добавление фильма"):
    """Событие добавления фильма в каталог.

    Воркер выберет шаблон и каналы для операции `film.created`
    и определит список всех пользователей.
    """

    request_id: RequestId
    operation: Literal["film.created"] = Field(
        title="Операция",
        description="Значение `film.created` означает добавление фильма.",
    )
    data: FilmData = Field(
        title="Данные фильма", description="Укажите добавленный фильм в `film_id`."
    )


Event = Annotated[Registration | FilmCreated, Field(discriminator="operation")]


class AllUsers(StrictModel, title="Все пользователи"):
    """Рассылка всем пользователям кинотеатра.

    Воркер сам запрашивает список получателей. Поле `user_ids` передавать нельзя.
    """

    type: Literal["all"] = Field(
        title="Охват рассылки", description="Укажите `all` для всей аудитории."
    )


class SelectedUsers(StrictModel, title="Выбранные пользователи"):
    """Рассылка одному или нескольким выбранным пользователям.

    Передайте непустой список идентификаторов. Воркер проверит получателей
    при обработке заявки.
    """

    type: Literal["users"] = Field(
        title="Охват рассылки", description="Укажите `users` для рассылки по списку."
    )
    user_ids: list[UUID] = Field(
        title="Получатели",
        description="Один или несколько UUID пользователей без повторов.",
        min_length=1,
        examples=[["4b357c01-7c7c-4c61-a559-3f67c8215b73"]],
    )

    @field_validator("user_ids")
    @classmethod
    def unique_users(cls, value: list[UUID]) -> list[UUID]:
        """Проверить уникальность получателей после преобразования строк в UUID.

        Возвращает список в исходном порядке. При повторе одного UUID, в том
        числе в разном регистре, возбуждает ValueError и API отвечает кодом 422.
        """
        if len(set(value)) != len(value):
            raise ValueError("Повторяющиеся получатели")
        return value


type Channel = Annotated[
    Literal["email", "websocket", "push"],
    Field(title="Канал доставки", description="Способ отправки одного уведомления."),
]


class Mailing(StrictModel, title="Заявка на рассылку"):
    """Заявка на ручную или периодическую рассылку.

    Отправитель выбирает версию шаблона, получателей и каналы доставки.
    Все получатели используют одни и те же общие данные рассылки.
    """

    request_id: RequestId
    template_version_id: UUID = Field(
        title="Версия шаблона",
        description="UUID конкретной версии шаблона. Общий UUID шаблона не подходит.",
        examples=["6f69c4a0-0424-4b79-94f8-a7824da0bc31"],
    )
    recipients: AllUsers | SelectedUsers = Field(
        title="Аудитория",
        description="Выберите `all` для всех или `users` со списком `user_ids`.",
        discriminator="type",
    )
    channels: list[Channel] = Field(
        title="Каналы доставки",
        description="Выберите хотя бы один канал без повторов. "
        "`email` — письмо, `websocket` — личный кабинет, `push` — пуш-уведомление.",
        min_length=1,
        max_length=3,
        examples=[["email", "push"]],
    )
    data: FilmData | EmptyData = Field(
        title="Общие данные",
        description="Укажите UUID фильма в `film_id` или пустой объект `{}`.",
    )

    @field_validator("channels")
    @classmethod
    def unique_channels(cls, value: list[Channel]) -> list[Channel]:
        """Проверить, что каждый канал указан только один раз.

        Возвращает каналы в порядке выбора. При повторе возбуждает ValueError,
        чтобы API отклонил всю заявку до публикации в RabbitMQ.
        """
        if len(set(value)) != len(value):
            raise ValueError("Повторяющиеся каналы")
        return value


class Accepted(BaseModel, title="Подтверждение приёма"):
    """Подтверждение приёма заявки в очередь.

    Брокер принял сообщение. Создание задачи и доставка уведомлений
    получателям происходят позднее.
    """

    request_id: UUID = Field(
        title="Идентификатор заявки", description="UUID из исходного запроса."
    )
    status: Literal["accepted"] = Field(
        default="accepted",
        title="Статус",
        description="Значение `accepted` подтверждает приём заявки брокером.",
    )


class Health(BaseModel, title="Готовность API"):
    """Результат успешной проверки готовности.

    Возвращается, когда канал RabbitMQ открыт и очереди настроены.
    """

    status: Literal["ok"] = Field(
        title="Состояние", description="Значение `ok` означает готовность к публикации."
    )


class ValidationIssue(BaseModel, title="Ошибка в заявке"):
    """Описание одного нарушения схемы запроса.

    По пути к полю можно определить, какую часть заявки требуется исправить.
    """

    loc: list[str | int] = Field(
        title="Путь к полю", description="Имена полей и индексы элементов списка."
    )
    msg: str = Field(title="Причина", description="Пояснение к ошибке проверки.")
    type: str = Field(title="Код ошибки", description="Тип нарушения схемы.")


class InvalidRequest(BaseModel, title="Ошибки проверки заявки"):
    """Ответ при отклонении заявки до публикации.

    Список содержит ошибки, обнаруженные при проверке структуры и значений полей.
    """

    detail: list[ValidationIssue] = Field(
        title="Ошибки", description="Перечень нарушений с указанием полей."
    )


class BrokerError(BaseModel, title="Ошибка связи с брокером"):
    """Ответ при недоступности канала или отсутствии подтверждения.

    После восстановления связи повторите заявку с прежним идентификатором.
    """

    detail: str = Field(
        title="Причина", description="Описание сбоя при работе с RabbitMQ."
    )
