"""Проверки на PostgreSQL с применёнными миграциями. Изменения откатываются."""

from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db import async_session, engine
from models import Delivery, MailingTask, TemplateTag, TemplateVersion


class DatabaseTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.addAsyncCleanup(engine.dispose)
        self.session = await self.enterAsyncContext(async_session())

    async def test_initial_tags(self) -> None:
        tags = await self.session.scalars(select(TemplateTag))
        self.assertEqual(
            {tag.name: (tag.source, tag.api_method, tag.field_path) for tag in tags},
            {
                "first_name": ("auth", "get_profile", "first_name"),
                "last_name": ("auth", "get_profile", "last_name"),
                "film_title": ("content", "get_film", "title"),
            },
        )

    async def test_deliveries_identify_recipients_across_channels(self) -> None:
        template = TemplateVersion(name="Тест", subject="Тема", body="Текст")
        self.session.add(template)
        await self.session.flush()
        task = MailingTask(
            id=uuid4(), template_version_id=template.id, channels=["email", "push"]
        )
        self.session.add(task)
        await self.session.flush()

        users = {uuid4(), uuid4()}
        self.session.add_all(
            Delivery(task_id=task.id, user_id=user, channel=channel)
            for user in users
            for channel in task.channels
        )
        found = await self.session.scalars(
            select(Delivery.user_id).where(Delivery.task_id == task.id).distinct()
        )
        self.assertCountEqual(found, users)

        duplicate = Delivery(
            task_id=task.id, user_id=next(iter(users)), channel="email"
        )
        self.session.add(duplicate)
        with self.assertRaises(IntegrityError):
            await self.session.flush()

    async def test_only_one_active_version(self) -> None:
        template = TemplateVersion(name="Тест", subject="Тема", body="Текст")
        self.session.add(template)
        await self.session.flush()
        self.session.add(
            TemplateVersion(
                template_id=template.template_id,
                version=2,
                name="Тест",
                subject="Тема",
                body="Новый текст",
            )
        )
        with self.assertRaises(IntegrityError):
            await self.session.flush()
