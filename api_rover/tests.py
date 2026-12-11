from datetime import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from api_rover.models import Rover, Telemetria


class RoverApiTests(APITestCase):
    password = 'test-only-password'

    def setUp(self):
        self.team_one = Group.objects.create(name='Equipe um')
        self.team_two = Group.objects.create(name='Equipe dois')
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username='api-test-user',
            password=self.password,
        )
        self.client = APIClient()

    def authenticate(self):
        self.user.groups.add(self.team_one)
        response = self.client.post(
            reverse('token_obtain_pair'),
            {
                'username': self.user.username,
                'password': self.password,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}"
        )

    def authenticate_as(self, user):
        self.user = user
        self.authenticate()

    def test_obtain_and_refresh_jwt_tokens(self):
        response = self.client.post(
            reverse('token_obtain_pair'),
            {
                'username': self.user.username,
                'password': self.password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        refresh_response = self.client.post(
            reverse('token_refresh'),
            {'refresh': response.data['refresh']},
            format='json',
        )

        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_response.data)

    def test_account_mode_is_resolved_from_the_authenticated_user(self):
        endpoint = reverse('account-mode')
        self.assertEqual(
            self.client.get(endpoint).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        users = get_user_model()
        igor = users.objects.create_user(username='Igor', password=self.password)
        tcc26 = users.objects.create_user(username='tcc26', password=self.password)

        self.authenticate_as(igor)
        igor_response = self.client.get(endpoint)
        self.assertEqual(igor_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            igor_response.data,
            {'username': 'Igor', 'demo_mode': False},
        )

        self.authenticate_as(tcc26)
        tcc26_response = self.client.get(endpoint)
        self.assertEqual(tcc26_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            tcc26_response.data,
            {'username': 'tcc26', 'demo_mode': True},
        )

    def test_rover_and_telemetry_endpoints_reject_unauthenticated_requests(self):
        self.assertEqual(
            self.client.get(reverse('rover-list')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(reverse('telemetria-list')).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_team_choices_are_available_only_to_staff(self):
        anonymous_response = self.client.get(reverse('equipe-list'))
        self.authenticate()
        regular_user_response = self.client.get(reverse('equipe-list'))

        admin = get_user_model().objects.create_user(
            username='api-test-team-admin',
            password=self.password,
            is_staff=True,
        )
        self.authenticate_as(admin)
        staff_response = self.client.get(reverse('equipe-list'))

        self.assertEqual(anonymous_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(regular_user_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(staff_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in staff_response.data},
            {self.team_one.pk, self.team_two.pk},
        )

    def test_authenticated_rover_list(self):
        rover = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover de teste',
            equipe=self.team_one,
        )
        Rover.objects.create(
            id_rover='ROVER-02',
            nome='Rover de outra equipe',
            equipe=self.team_two,
        )
        self.authenticate()

        response = self.client.get(reverse('rover-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id_rover'], rover.id_rover)

    def test_user_cannot_read_rover_from_another_team_by_list_or_id(self):
        Rover.objects.create(
            id_rover='ROVER-OTHER',
            nome='Rover de outra equipe',
            equipe=self.team_two,
        )
        Rover.objects.create(
            id_rover='ROVER-UNASSIGNED',
            nome='Rover legado sem equipe',
            equipe=None,
        )
        self.authenticate()

        response = self.client.get(reverse('rover-list'))
        detail_response = self.client.get(
            reverse('rover-detail', kwargs={'pk': 'ROVER-OTHER'})
        )
        unassigned_detail_response = self.client.get(
            reverse('rover-detail', kwargs={'pk': 'ROVER-UNASSIGNED'})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            unassigned_detail_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_sees_rovers_from_each_group_they_belong_to(self):
        Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover da equipe um',
            equipe=self.team_one,
        )
        Rover.objects.create(
            id_rover='ROVER-02',
            nome='Rover da equipe dois',
            equipe=self.team_two,
        )
        self.user.groups.add(self.team_two)
        self.authenticate()

        response = self.client.get(reverse('rover-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id_rover'] for item in response.data},
            {'ROVER-01', 'ROVER-02'},
        )

    def test_telemetry_list_filter_and_detail_respect_team_scope(self):
        rover_one = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover um',
            equipe=self.team_one,
        )
        rover_two = Rover.objects.create(
            id_rover='ROVER-02',
            nome='Rover dois',
            equipe=self.team_two,
        )
        telemetry_one = Telemetria.objects.create(
            rover=rover_one,
            temperatura_ar=22.5,
        )
        telemetry_two = Telemetria.objects.create(
            rover=rover_two,
            temperatura_ar=24.0,
        )
        self.authenticate()

        response = self.client.get(reverse('telemetria-list'))
        filtered_response = self.client.get(
            reverse('telemetria-list'),
            {'rover': rover_one.id_rover},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(filtered_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered_response.data), 1)
        self.assertEqual(filtered_response.data[0]['id'], telemetry_one.id)
        self.assertEqual(
            filtered_response.data[0]['temperatura_ar'],
            22.5,
        )
        other_team_filter = self.client.get(
            reverse('telemetria-list'),
            {'rover': rover_two.id_rover},
        )
        other_team_detail = self.client.get(
            reverse('telemetria-detail', kwargs={'pk': telemetry_two.pk})
        )
        self.assertEqual(other_team_filter.status_code, status.HTTP_200_OK)
        self.assertEqual(other_team_filter.data, [])
        self.assertEqual(other_team_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_rover_creation_requires_name(self):
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            username='api-test-admin',
            password=self.password,
            is_staff=True,
        )
        self.authenticate_as(admin)

        response = self.client.post(
            reverse('rover-list'),
            {'id_rover': 'ROVER-NEW', 'equipe': self.team_one.pk},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('nome', response.data)

    def test_rover_creation_requires_an_explicit_team(self):
        admin = get_user_model().objects.create_user(
            username='api-test-no-team-admin',
            password=self.password,
            is_staff=True,
        )
        self.authenticate_as(admin)

        response = self.client.post(
            reverse('rover-list'),
            {'id_rover': 'ROVER-NEW', 'nome': 'Rover sem equipe'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('equipe', response.data)

    def test_regular_user_cannot_create_update_or_delete_rovers(self):
        rover = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover de teste',
            equipe=self.team_one,
        )
        self.authenticate()

        create_response = self.client.post(
            reverse('rover-list'),
            {
                'id_rover': 'ROVER-NEW',
                'nome': 'Rover novo',
                'equipe': self.team_one.pk,
            },
            format='json',
        )
        update_response = self.client.patch(
            reverse('rover-detail', kwargs={'pk': rover.pk}),
            {'nome': 'Alterado'},
            format='json',
        )
        put_response = self.client.put(
            reverse('rover-detail', kwargs={'pk': rover.pk}),
            {
                'id_rover': rover.id_rover,
                'nome': 'Alterado por PUT',
                'equipe': self.team_one.pk,
                'bateria': rover.bateria,
            },
            format='json',
        )
        delete_response = self.client.delete(
            reverse('rover-detail', kwargs={'pk': rover.pk})
        )

        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(put_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(delete_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_view_all_and_manage_rovers(self):
        rover_one = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover um',
            equipe=self.team_one,
        )
        rover_two = Rover.objects.create(
            id_rover='ROVER-02',
            nome='Rover dois',
            equipe=self.team_two,
        )
        admin = get_user_model().objects.create_user(
            username='api-test-staff',
            password=self.password,
            is_staff=True,
        )
        self.authenticate_as(admin)

        list_response = self.client.get(reverse('rover-list'))
        create_response = self.client.post(
            reverse('rover-list'),
            {
                'id_rover': 'ROVER-NEW',
                'nome': 'Rover novo',
                'equipe': self.team_two.pk,
            },
            format='json',
        )
        update_response = self.client.patch(
            reverse('rover-detail', kwargs={'pk': rover_one.pk}),
            {'nome': 'Rover atualizado'},
            format='json',
        )
        delete_response = self.client.delete(
            reverse('rover-detail', kwargs={'pk': rover_two.pk})
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 2)
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_telemetry_api_is_read_only_for_regular_users_and_staff(self):
        rover = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover de teste',
            equipe=self.team_one,
        )
        telemetry = Telemetria.objects.create(
            rover=rover,
            temperatura_ar=22.5,
        )
        other_team_rover = Rover.objects.create(
            id_rover='ROVER-OTHER',
            nome='Rover de outra equipe',
            equipe=self.team_two,
        )
        Telemetria.objects.create(
            rover=other_team_rover,
            temperatura_ar=24.0,
        )
        staff = get_user_model().objects.create_user(
            username='api-test-telemetry-staff',
            password=self.password,
            is_staff=True,
        )

        for user, expected_count in ((self.user, 1), (staff, 2)):
            with self.subTest(is_staff=user.is_staff):
                self.authenticate_as(user)
                list_url = reverse('telemetria-list')
                detail_url = reverse(
                    'telemetria-detail',
                    kwargs={'pk': telemetry.pk},
                )
                self.assertEqual(
                    self.client.get(list_url).status_code,
                    status.HTTP_200_OK,
                )
                self.assertEqual(
                    len(self.client.get(list_url).data),
                    expected_count,
                )
                self.assertEqual(
                    self.client.post(
                        list_url,
                        {'rover': rover.id_rover, 'temperatura_ar': 25.0},
                        format='json',
                    ).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
                self.assertEqual(
                    self.client.put(
                        detail_url,
                        {'rover': rover.id_rover, 'temperatura_ar': 25.0},
                        format='json',
                    ).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
                self.assertEqual(
                    self.client.patch(
                        detail_url,
                        {'temperatura_ar': 25.0},
                        format='json',
                    ).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )
                self.assertEqual(
                    self.client.delete(detail_url).status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

        telemetry.refresh_from_db()
        self.assertEqual(telemetry.temperatura_ar, 22.5)

    def test_unknown_rover_does_not_leak_telemetry(self):
        self.authenticate()

        detail_response = self.client.get(
            reverse('rover-detail', kwargs={'pk': 'ROVER-UNKNOWN'})
        )
        filtered_telemetry_response = self.client.get(
            reverse('telemetria-list'),
            {'rover': 'ROVER-UNKNOWN'},
        )
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            filtered_telemetry_response.status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(filtered_telemetry_response.data, [])

    @override_settings(ROVER_SIMULATION_ENABLED=True)
    def test_simulation_is_available_only_to_igor_and_preserves_real_data(self):
        rover = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover Alcoazul 01',
            equipe=self.team_one,
        )
        real_telemetries = [
            Telemetria.objects.create(
                rover=rover,
                temperatura_ar=25.0,
                umidade_solo=45.0,
            ),
            Telemetria.objects.create(
                rover=rover,
                temperatura_ar=26.0,
                umidade_solo=46.0,
            ),
        ]
        users = get_user_model()
        igor = users.objects.create_user(
            username='Igor',
            password=self.password,
            is_staff=True,
        )
        second_user = users.objects.create_user(
            username='tcc26',
            password=self.password,
            is_staff=True,
        )

        self.authenticate_as(igor)
        igor_rovers = self.client.get(reverse('rover-list'))
        self.assertEqual(
            [item['id_rover'] for item in igor_rovers.data],
            [rover.id_rover],
        )
        igor_response = self.client.get(
            reverse('telemetria-list'),
            {'rover': rover.id_rover},
        )

        self.assertEqual(igor_response.status_code, status.HTTP_200_OK)
        self.assertIn('no-store', igor_response['Cache-Control'])
        self.assertGreater(len(igor_response.data), len(real_telemetries))
        self.assertEqual(
            {item['id'] for item in igor_response.data if item['id'] > 0},
            {item.pk for item in real_telemetries},
        )
        simulated = [
            item for item in igor_response.data if item['id'] < 0
        ]
        self.assertEqual(len(simulated), 673)
        self.assertTrue(
            {
                'temperatura_ar',
                'umidade_solo',
                'umidade_ar',
                'qualidade_ar',
                'sinal_lora_rssi',
                'latitude',
                'longitude',
                'chuva',
                'bateria',
            }.issubset(simulated[0])
        )
        self.assertEqual(
            {item['chuva'] for item in simulated},
            {True, False},
        )
        self.assertTrue(
            all(
                20 <= item['umidade_solo'] <= 80
                and 35 <= item['umidade_ar'] <= 90
                and 18 <= item['temperatura_ar'] <= 38
                and -120 <= item['sinal_lora_rssi'] <= -50
                and 0 <= item['qualidade_ar'] <= 100
                and 0 <= item['bateria'] <= 100
                for item in simulated
            )
        )
        self.assertTrue(
            all(
                -21.21 < float(item['latitude']) < -21.20
                for item in simulated
            )
        )
        self.assertTrue(
            all(
                -50.44 < float(item['longitude']) < -50.42
                for item in simulated
            )
        )
        sample_times = [
            datetime.fromisoformat(item['data_hora'].replace('Z', '+00:00'))
            for item in simulated
        ]
        self.assertGreaterEqual(
            (sample_times[0] - sample_times[-1]).total_seconds(),
            7 * 24 * 60 * 60,
        )
        for period_hours, minimum_samples in (
            (1, 5),
            (6, 25),
            (24, 97),
            (168, 673),
        ):
            with self.subTest(period_hours=period_hours):
                samples_in_period = sum(
                    (sample_times[0] - item).total_seconds()
                    <= period_hours * 60 * 60
                    for item in sample_times
                )
                self.assertGreaterEqual(
                    samples_in_period,
                    minimum_samples,
                )

        self.authenticate_as(second_user)
        second_rovers = self.client.get(reverse('rover-list'))
        second_response = self.client.get(
            reverse('telemetria-list'),
            {'rover': rover.id_rover},
        )

        self.assertEqual(
            [item['id_rover'] for item in second_rovers.data],
            [rover.id_rover],
        )
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in second_response.data},
            {item.pk for item in real_telemetries},
        )
        self.assertEqual(
            Telemetria.objects.filter(rover=rover).count(),
            len(real_telemetries),
        )

    @override_settings(ROVER_SIMULATION_ENABLED=False)
    def test_disabled_simulation_returns_only_real_telemetry_for_igor(self):
        rover = Rover.objects.create(
            id_rover='ROVER-01',
            nome='Rover Alcoazul 01',
            equipe=self.team_one,
        )
        telemetry = Telemetria.objects.create(
            rover=rover,
            temperatura_ar=25.0,
        )
        igor = get_user_model().objects.create_user(
            username='Igor',
            password=self.password,
            is_staff=True,
        )
        self.authenticate_as(igor)

        response = self.client.get(
            reverse('telemetria-list'),
            {'rover': rover.id_rover},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in response.data],
            [telemetry.pk],
        )

    @override_settings(ROVER_SIMULATION_ENABLED=True)
    def test_all_five_simulations_have_independent_histories_and_are_igor_only(self):
        rover_names = {
            'ROVER-01': 'Rover Alcoazul 01',
            'ROVER-02': 'Rover Santa Marina 01',
            'ROVER-03': 'Rover Aralco 01',
            'ROVER-04': 'Rover Aralco 02',
            'ROVER-05': 'Rover Aralco 03',
        }
        real_telemetries = {}
        for rover_id, name in rover_names.items():
            rover = Rover.objects.create(
                id_rover=rover_id,
                nome=name,
                equipe=self.team_one,
            )
            real_telemetries[rover_id] = Telemetria.objects.create(
                rover=rover,
                temperatura_ar=24.0,
                latitude=-22.0 if rover_id == 'ROVER-02' else None,
                longitude=-47.0 if rover_id == 'ROVER-02' else None,
            )

        users = get_user_model()
        igor = users.objects.create_user(
            username='Igor',
            password=self.password,
            is_staff=True,
        )
        second_user = users.objects.create_user(
            username='tcc26',
            password=self.password,
            is_staff=True,
        )

        self.authenticate_as(igor)
        rover_response = self.client.get(reverse('rover-list'))
        self.assertEqual(rover_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id_rover'] for item in rover_response.data},
            set(rover_names),
        )

        histories = {}
        latest_signatures = {}
        latest_positions = {}
        latest_timestamps = {}
        for rover_id in rover_names:
            with self.subTest(rover_id=rover_id):
                response = self.client.get(
                    reverse('telemetria-list'),
                    {'rover': rover_id},
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertIn('no-store', response['Cache-Control'])

                simulated = [
                    item for item in response.data if item['id'] < 0
                ]
                self.assertEqual(len(simulated), 673)
                self.assertTrue(
                    all(item['rover'] == rover_id for item in simulated)
                )
                self.assertEqual(
                    {
                        item['id']
                        for item in response.data
                        if item['id'] > 0
                    },
                    {real_telemetries[rover_id].pk},
                )
                self.assertEqual(
                    {item['chuva'] for item in simulated},
                    {True, False},
                )
                self.assertTrue(
                    all(
                        20 <= item['umidade_solo'] <= 80
                        and 35 <= item['umidade_ar'] <= 90
                        and 18 <= item['temperatura_ar'] <= 38
                        and -120 <= item['sinal_lora_rssi'] <= -50
                        and 0 <= item['qualidade_ar'] <= 100
                        and 0 <= item['bateria'] <= 100
                        for item in simulated
                    )
                )

                sample_times = [
                    datetime.fromisoformat(
                        item['data_hora'].replace('Z', '+00:00')
                    )
                    for item in simulated
                ]
                self.assertGreaterEqual(
                    (sample_times[0] - sample_times[-1]).total_seconds(),
                    7 * 24 * 60 * 60,
                )
                for period_hours, minimum_samples in (
                    (1, 5),
                    (6, 25),
                    (24, 97),
                    (168, 673),
                ):
                    samples_in_period = sum(
                        (sample_times[0] - item).total_seconds()
                        <= period_hours * 60 * 60
                        for item in sample_times
                    )
                    self.assertGreaterEqual(
                        samples_in_period,
                        minimum_samples,
                    )

                latest = simulated[0]
                latest_signatures[rover_id] = (
                    latest['umidade_solo'],
                    latest['umidade_ar'],
                    latest['temperatura_ar'],
                    latest['sinal_lora_rssi'],
                    latest['qualidade_ar'],
                )
                latest_positions[rover_id] = (
                    float(latest['latitude']),
                    float(latest['longitude']),
                )
                latest_timestamps[rover_id] = latest['data_hora']
                histories[rover_id] = tuple(
                    (
                        item['umidade_solo'],
                        item['umidade_ar'],
                        item['temperatura_ar'],
                        item['sinal_lora_rssi'],
                        item['qualidade_ar'],
                    )
                    for item in simulated
                )

        refresh_response = self.client.get(
            reverse('telemetria-list'),
            {'rover': 'ROVER-03'},
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        refreshed_latest = next(
            item
            for item in refresh_response.data
            if item['id'] < 0
        )
        self.assertNotEqual(
            refreshed_latest['data_hora'],
            latest_timestamps['ROVER-03'],
        )

        self.assertEqual(
            len(set(latest_signatures.values())),
            len(rover_names),
        )
        self.assertEqual(
            len(set(latest_positions.values())),
            len(rover_names),
        )
        self.assertEqual(len(set(histories.values())), len(rover_names))
        self.assertEqual(len(set(latest_timestamps.values())), len(rover_names))
        self.assertEqual(latest_positions['ROVER-02'], (-22.0, -47.0))

        self.authenticate_as(second_user)
        second_rovers = self.client.get(reverse('rover-list'))
        self.assertEqual(
            {item['id_rover'] for item in second_rovers.data},
            set(rover_names),
        )
        for rover_id in rover_names:
            with self.subTest(second_user_rover_id=rover_id):
                response = self.client.get(
                    reverse('telemetria-list'),
                    {'rover': rover_id},
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertTrue(
                    all(item['id'] > 0 for item in response.data)
                )
                self.assertEqual(
                    {item['id'] for item in response.data},
                    {real_telemetries[rover_id].pk},
                )

        for rover_id, telemetry in real_telemetries.items():
            with self.subTest(preserved_rover=rover_id):
                self.assertEqual(
                    Telemetria.objects.filter(rover_id=rover_id).count(),
                    1,
                )
                self.assertTrue(
                    Telemetria.objects.filter(pk=telemetry.pk).exists()
                )
