cmake_minimum_required(VERSION 3.20)
project(TrainingHubSecurityTests LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Drogon CONFIG REQUIRED)
find_package(unofficial-argon2 CONFIG REQUIRED)

add_executable(security_tests
    security_tests.cpp
    ../src/security/PasswordHasher.cpp
    ../src/security/SessionManager.cpp
)
target_compile_features(security_tests PRIVATE cxx_std_20)
target_include_directories(security_tests PRIVATE ../include)
target_link_libraries(security_tests PRIVATE Drogon::Drogon unofficial::argon2::libargon2)

add_executable(sqlite_foreign_keys_tests
    sqlite_foreign_keys_tests.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(sqlite_foreign_keys_tests PRIVATE ../include)
target_link_libraries(sqlite_foreign_keys_tests PRIVATE Drogon::Drogon SQLite3_lib)

enable_testing()
add_executable(authorization_tests
    authorization_tests.cpp
    ../src/security/AuthorizationService.cpp
    ../src/repositories/AuthContextRepository.cpp
)
target_include_directories(authorization_tests PRIVATE ../include)
target_link_libraries(authorization_tests PRIVATE Drogon::Drogon)
add_test(NAME authorization COMMAND authorization_tests)
add_test(NAME security COMMAND security_tests)
add_test(NAME sqlite_foreign_keys COMMAND sqlite_foreign_keys_tests)

add_executable(matricula_ciclo_vida_tests
    matricula_ciclo_vida_tests.cpp
    ../src/services/MatriculaService.cpp
    ../src/repositories/MatriculaRepository.cpp
    ../src/security/AuthorizationService.cpp
    ../src/repositories/AuthContextRepository.cpp
)
target_include_directories(matricula_ciclo_vida_tests PRIVATE ../include)
target_link_libraries(matricula_ciclo_vida_tests PRIVATE Drogon::Drogon)
add_test(NAME matricula_ciclo_vida COMMAND matricula_ciclo_vida_tests)

add_executable(treino_repository_tests
    treino_repository_tests.cpp
    ../src/repositories/TreinoRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(treino_repository_tests PRIVATE ../include)
target_link_libraries(treino_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME treino_repository COMMAND treino_repository_tests)
set_tests_properties(treino_repository PROPERTIES TIMEOUT 30)

add_executable(treino_exercicio_repository_tests
    treino_exercicio_repository_tests.cpp
    ../src/repositories/TreinoExercicioRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(treino_exercicio_repository_tests PRIVATE ../include)
target_link_libraries(treino_exercicio_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME treino_exercicio_repository COMMAND treino_exercicio_repository_tests)
set_tests_properties(treino_exercicio_repository PROPERTIES TIMEOUT 30)

add_executable(aluno_treino_repository_tests
    aluno_treino_repository_tests.cpp
    ../src/repositories/AlunoTreinoRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(aluno_treino_repository_tests PRIVATE ../include)
target_link_libraries(aluno_treino_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME aluno_treino_repository COMMAND aluno_treino_repository_tests)
set_tests_properties(aluno_treino_repository PROPERTIES TIMEOUT 30)

add_executable(restricao_aluno_repository_tests
    restricao_aluno_repository_tests.cpp
    ../src/repositories/RestricaoAlunoRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(restricao_aluno_repository_tests PRIVATE ../include)
target_link_libraries(restricao_aluno_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME restricao_aluno_repository COMMAND restricao_aluno_repository_tests)
set_tests_properties(restricao_aluno_repository PROPERTIES TIMEOUT 30)

# Pure engine (TH-52 to TH-57): no Drogon or SQLite in the code under test.
add_executable(motor_recomendacao_tests
    motor_recomendacao/selecao_tests.cpp
    motor_recomendacao/filtro_tests.cpp
    motor_recomendacao/combinacoes_tests.cpp
    motor_recomendacao/distribuicao_tests.cpp
    motor_recomendacao/pontuacao_tests.cpp
    ../src/optimization/RecomendacaoModelo.cpp
    ../src/optimization/FiltroExercicios.cpp
    ../src/optimization/CombinacoesGrupos.cpp
    ../src/optimization/DistribuicaoDias.cpp
    ../src/optimization/PontuacaoRecomendacao.cpp
    ../src/optimization/MotorRecomendacao.cpp
)
target_include_directories(motor_recomendacao_tests PRIVATE ../include)
add_test(NAME motor_recomendacao COMMAND motor_recomendacao_tests)
set_tests_properties(motor_recomendacao PROPERTIES TIMEOUT 30)

add_executable(recomendacao_repository_tests
    recomendacao_repository_tests.cpp
    ../src/repositories/RecomendacaoRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(recomendacao_repository_tests PRIVATE ../include)
target_link_libraries(recomendacao_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME recomendacao_repository COMMAND recomendacao_repository_tests)
set_tests_properties(recomendacao_repository PROPERTIES TIMEOUT 30)

# TH-58: approval flow (draft, adjustments, transactional approval, rejection).
add_executable(recomendacao_aprovacao_repository_tests
    recomendacao_aprovacao_repository_tests.cpp
    ../src/repositories/RecomendacaoRepository.cpp
    ../src/database/SqliteConfig.cpp
)
target_include_directories(recomendacao_aprovacao_repository_tests PRIVATE ../include)
target_link_libraries(recomendacao_aprovacao_repository_tests PRIVATE Drogon::Drogon SQLite3_lib)
add_test(NAME recomendacao_aprovacao_repository COMMAND recomendacao_aprovacao_repository_tests)
set_tests_properties(recomendacao_aprovacao_repository PROPERTIES TIMEOUT 60)
